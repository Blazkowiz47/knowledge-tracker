#!/usr/bin/env python3
"""Opt-in v2 project commitments. Only record writes, and only to today's journal."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
import memory

EVENT = '```bhaan-event'
SNAPSHOT = '```bhaan-snapshot'
UTC = dt.timezone.utc


def require(condition, message):
    if not condition:
        raise ValueError(message)


def registry(path):
    try:
        import yaml
    except ImportError:
        # Use Ruby safe loading when PyYAML is unavailable.
        result = subprocess.run(
            ['ruby', '-ryaml', '-rjson', '-e', 'puts JSON.generate(YAML.safe_load(STDIN.read))'],
            input=path.read_text(), text=True, capture_output=True, timeout=5)
        require(not result.returncode, 'Invalid KB registry')
        return json.loads(result.stdout)
    try:
        return yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        raise ValueError('Invalid KB registry') from exc


def scope(root):
    layout = memory.read(root / 'layout.json')
    project = memory.slug(layout['project'])
    cfg = memory.read(root / 'integrations/bhaan.json')
    require(layout['version'] == 2 and cfg['enabled'] is True and cfg['project'] == project
            and cfg['schema'] == 1, 'Project is not enabled for commitments')
    kb = Path(os.environ.get('KB_ROOT', ''))
    require(kb.is_absolute() and (kb / 'wiki/workstreams').is_dir(), 'Invalid KB_ROOT')
    nodes = registry(kb / 'system/registry/nodes.yaml')
    name = os.environ.get('KB_NODE_NAME')
    matches = [key for key, entry in nodes['nodes'].items()
               if name == key or name in entry.get('aliases', [])]
    require(len(matches) == 1, 'Unknown or ambiguous KB_NODE_NAME')
    node = memory.slug(matches[0])
    entry = registry(kb / 'system/registry/projects.yaml')['projects'][project]
    path = Path(entry['paths'][node])
    require(path.is_absolute() and (path / 'memory').resolve() == root
            and entry['workstream'] == f'wiki/workstreams/{project}/index.md',
            'Project checkout does not match registry')
    stream = kb / entry['workstream']
    require(stream.is_file() and stream.resolve().is_relative_to(kb.resolve()),
            'Missing or invalid workstream')
    view = stream.with_name('commitments.md')
    require(not view.is_symlink(), 'Refusing linked snapshot')
    labels = [project, *cfg.get('aliases', [])]
    require(all(isinstance(s, str) and s.strip() and s.strip().casefold() != 'unsorted'
                for s in labels), 'Invalid board labels')
    return project, node, nodes['coordinator'], view, layout.get('timezone', 'UTC'), labels


def line(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 500 and not any(
        ord(c) < 32 or c in "\x85\u2028\u2029" for c in value)


def validate_card(card):
    require(set(card) == {'id', 'title', 'revision', 'lane'}
            and line(card['id']) and line(card['title'])
            and card['lane'] in ('Inbox', 'Waiting', 'Attention', 'In progress')
            and type(card['revision']) is int and card['revision'] >= 0, 'Invalid snapshot card')


def board(project, node, labels):
    path = Path.home() / 'Library/Application Support/Bhaan/board.sqlite3'
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        require(db.execute('PRAGMA user_version').fetchone() == (1,), 'Unsupported Bhaan schema')
        revision, = db.execute('SELECT revision FROM board WHERE singleton=1').fetchone()
        cards = []
        # Bind only the configured labels. Never return notes or original capture text.
        query = """SELECT id,revision,json_extract(payload,'$.title'),json_extract(payload,'$.lane')
                   FROM cards WHERE coalesce(json_extract(payload,'$.example'),0)=0
                   AND coalesce(json_extract(payload,'$.done'),0)=0
                   AND lower(trim(json_extract(payload,'$.project'))) IN (""" + ','.join(
                       '?' for _ in labels) + ') ORDER BY position'
        for key, rev, title, lane in db.execute(query, [s.strip().lower() for s in labels]):
            card = dict(id=key, revision=rev, title=' '.join(title.split())[:500], lane=lane)
            validate_card(card)
            cards.append(card)
        return dict(schema=1, project=project, host=node, revision=revision, open=cards,
                    generated_at=dt.datetime.now(UTC).isoformat(timespec='seconds'))
    finally:
        db.close()


def blocks(text, marker):
    lines = text.splitlines()
    for index, value in enumerate(lines):
        if value == marker:
            require(lines[index + 2:index + 3] == ['```'], 'Malformed commitment block')
            yield json.loads(lines[index + 1])


def snapshot(view, project, host):
    data, = blocks(view.read_text(), SNAPSHOT)
    require(set(data) == {'schema', 'project', 'host', 'revision', 'open', 'generated_at'}
            and data['project'] == project and data['schema'] == 1 and data['host'] == host
            and type(data['revision']) is int and data['revision'] >= 0
            and isinstance(data['open'], list), 'Invalid project snapshot')
    for card in data['open']:
        validate_card(card)
    require(len({c['id'] for c in data['open']}) == len(data['open']), 'Repeated card')
    age = dt.datetime.now(UTC) - dt.datetime.fromisoformat(data['generated_at'])
    return data, 'snapshot' if 0 <= age.total_seconds() < 86400 else 'historical'


def render(data):
    print('# Open commitments\n')
    print('Generated view for `' + data['project'] + '` at ' + data['generated_at'] +
          '. Check the live board before acting.\n')
    if not data['open']:
        print('No matching open cards at export time.')
    for card in data['open']:
        title = re.sub(r'([^\w\s])', r'\\\1', card['title'])
        print(f"- {title} ({card['lane']})")
    print('\n' + SNAPSHOT, json.dumps(data, ensure_ascii=False), '```', sep='\n')


def validate_payload(item):
    require(isinstance(item, dict), 'Expected one object')
    kind = item['kind']
    require(kind in ('confirmed', 'proposal', 'evidence'), 'Unsupported event kind')
    fields = {'kind', 'source'}
    if kind == 'evidence':
        fields.update(('fact', 'card_id', 'base_revision'))
        require(type(item['base_revision']) is int and item['base_revision'] >= 0,
                'Missing card revision')
    else:
        fields.add('title')
    require(set(item) == fields and all(line(item[k]) for k in fields - {'base_revision'}),
            'Use only the documented fields and short single-line values')


def event_id(project, payload):
    raw = json.dumps([project, payload], sort_keys=True, ensure_ascii=False)
    return 'evt-' + hashlib.sha256(raw.encode()).hexdigest()[:32]


def history(root, project):
    events = {}
    records = memory.records(root)
    for record in records:
        if record.get('project') != project:
            continue
        journal = Path(record['current_path'])
        require(journal.is_relative_to(root), 'Journal outside memory')
        for event in blocks(journal.read_text(), EVENT):
            key = event['event_id']
            payload = {k: v for k, v in event.items()
                       if k not in ('schema', 'project', 'event_id', 'record_id', 'at')}
            validate_payload(payload)
            require(event['schema'] == 1 and event['project'] == project
                    and event['record_id'] == record['record_id'] and line(event['at'])
                    and key == event_id(project, payload), 'Invalid journal event')
            require(key not in events or events[key] == event, 'Conflicting event ID')
            events[key] = event
    require(records == memory.records(root), 'Memory changed during lookup. Retry after handoff.')
    return events


def normalize(title):
    return ' '.join(title.casefold().split())


def append_event(root, project, node, timezone, live, payload):
    token = memory.acquire(root, 'commitments-' + str(os.getpid()))
    try:
        require(not list(root.glob('.rollover-*.json')), 'Resume memory rollover first')
        policy = memory.read(root / 'integrations/bhaan.json')
        require(policy['enabled'] is True and policy['project'] == project and
                memory.read(root / 'layout.json')['project'] == project, 'Policy changed')
        folder = root / 'active' / node
        record = memory.read(folder / 'record.json')
        now = dt.datetime.now(ZoneInfo(timezone))
        require(record['project'] == project and record['node'] == node and
                record['work_date'] == now.date().isoformat(), 'Follow memory rollover first')
        events = history(root, project)
        key = event_id(project, payload)
        if key in events:
            return {'result': 'already recorded', 'event_id': key}
        if payload['kind'] == 'evidence':
            require(any(c['id'] == payload['card_id'] and c['revision'] == payload['base_revision']
                        for c in live), 'No current matching card revision. Retain the fact in memory.')
        else:
            title = normalize(payload['title'])
            matches = [c['id'] for c in live if normalize(c['title']) == title]
            if matches:
                return {'result': 'matching card in context', 'card_ids': matches}
            for old in events.values():
                if normalize(old.get('title', '')) == title and (
                        old['kind'] == 'confirmed' or payload['kind'] == 'proposal'):
                    return {'result': 'already recorded', 'event_id': old['event_id']}
        event = dict(payload, schema=1, project=project, event_id=key,
                     record_id=record['record_id'], at=now.isoformat(timespec='seconds'))
        journal = folder / 'journal.md'
        require(journal.resolve().is_relative_to(root) and not journal.is_symlink(),
                'Unexpected journal location')
        block = '\n\n' + EVENT + '\n' + json.dumps(event, ensure_ascii=False) + '\n```\n'
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            tmp.write(journal.read_bytes() + block.encode())
        try:
            os.replace(tmp.name, journal)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return {'result': 'recorded locally', 'event_id': key}
    finally:
        memory.release(root, token)


def run(args):
    payload = json.load(sys.stdin) if args.command == 'record' else None
    root = Path('memory').resolve()
    project, node, host, view, zone, labels = scope(root)
    mode, data = 'unavailable', {'open': []}
    if node == host and args.command != 'events':
        try:
            data, mode = board(project, node, labels), 'live'
        except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError):
            if args.command == 'render':
                raise
    if args.command == 'render':
        require(mode == 'live', 'Only the coordinator can generate this view')
        render(data)
        return
    if mode != 'live' and args.command != 'events':
        try:
            data, mode = snapshot(view, project, host)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass
    if args.command == 'record':
        validate_payload(payload)
        if payload['kind'] == 'evidence':
            require(mode == 'live', 'Evidence requires a live revision')
        # A recent snapshot can flag duplicates but never validates progress.
        cards = data['open'] if mode in ('live', 'snapshot') else []
        result = append_event(root, project, node, zone, cards, payload)
    else:
        def check():
            require(not (root / '.write-lock').exists() and not list(root.glob('.rollover-*.json')),
                    'Memory is busy. Retry after handoff.')
        check()
        events = history(root, project)
        check()
        if args.command == 'events':
            result = list(events.values())
        else:
            confirmed = {normalize(e['title']) for e in events.values() if e['kind'] == 'confirmed'}
            pending = [e for e in events.values() if e['kind'] != 'proposal'
                       or normalize(e['title']) not in confirmed]
            result = dict(project=project, source=mode, board=data, journal_events=pending)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['context', 'events', 'record', 'render'])
    try:
        run(parser.parse_args())
    except (AttributeError, KeyError, TypeError, ValueError, OSError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.exit(1, 'Commitments unavailable: ' + str(exc) + '\n')
