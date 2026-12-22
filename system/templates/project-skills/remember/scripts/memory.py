#!/usr/bin/env python3
"""Progressive memory: explicit write lock, read-only discovery, recoverable rollover."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import uuid


def read(path):
    return json.loads(path.read_text())


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(temp, path)


def slug(value):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', value):
        raise ValueError('Invalid node/project slug')
    return value


def require_lock(root, token):
    if not token or read(root / '.write-lock/owner.json')['token'] != token:
        raise ValueError('A matching write-lock token is required')


def acquire(root, owner):
    lock = root / '.write-lock'
    lock.mkdir()  # atomic; never steal an existing lock
    token = str(uuid.uuid4())
    put(lock / 'owner.json', {'token': token, 'owner': owner,
                             'created_at': dt.datetime.now(dt.timezone.utc).isoformat()})
    return token


def release(root, token):
    require_lock(root, token)
    (root / '.write-lock/owner.json').unlink()
    (root / '.write-lock').rmdir()


def records(root):
    """Hash journals, not derived summaries; keep legacy logical paths across moves."""
    result, identities, record_ids, days = [], set(), set(), set()
    for file in sorted(list((root / 'active').glob('*/record.json')) +
                       list((root / 'history').glob('*/record.json'))):
        record = read(file)
        dt.date.fromisoformat(record['work_date'])
        slug(record['node']); slug(record['project'])
        day_key = (record['project'], record['work_date'], record['node'])
        if record['record_id'] in record_ids or day_key in days:
            raise ValueError('Duplicate record ID or project/date/node bundle')
        record_ids.add(record['record_id']); days.add(day_key)
        if file.parent.parent.name == 'active' and file.parent.name != record['node']:
            raise ValueError('Active directory/node mismatch')
        sources = record.get('sources')
        if sources is None:
            sources = [{'logical_source': record['logical_source'], 'path': 'journal.md',
                        'record_id': record['record_id']}]
        elif not sources or file.parent.parent.name != 'history':
            raise ValueError('Explicit source collections are historical migration bundles only')
        for source in sources:
            key = source['logical_source']
            if not key.startswith('memory/notes/' + record['work_date']):
                raise ValueError('Logical source/date mismatch')
            if not re.fullmatch(r'memory/notes/\d{4}-\d{2}-\d{2}(?:-[a-z0-9-]+)?\.md', key):
                raise ValueError('Invalid logical source: ' + key)
            if key in identities:
                raise ValueError('Duplicate daily identity: ' + key)
            identities.add(key)
            journal = (file.parent / source['path']).resolve()
            if not journal.is_relative_to(file.parent.resolve()):
                raise ValueError('Source path escapes historical bundle')
            metadata = {k: v for k, v in record.items() if k != 'sources'}
            metadata.update(source)
            # Preserve verified ledger identities after checkout moves or copies.
            original = metadata.get('original_source')
            absolute_source = ((root.parent / key).as_posix()
                               if original is None or original == key else original)
            if not isinstance(absolute_source, str) or not absolute_source.endswith('/' + key) or not (
                    PurePosixPath(absolute_source).is_absolute() or re.match(r'^[A-Za-z]:/', absolute_source)):
                raise ValueError('Invalid original source: ' + str(absolute_source))
            if absolute_source in identities:
                raise ValueError('Duplicate absolute source: ' + absolute_source)
            identities.add(absolute_source)
            result.append({**metadata, 'source': absolute_source,
                           'current_path': str(journal),
                           'summary_path': str(file.parent / 'index.md'),
                           'source_hash': hashlib.sha256(journal.read_bytes()).hexdigest()})
    for journal in sorted((root / 'notes').glob('*.md')):
        match = re.fullmatch(r'(\d{4}-\d{2}-\d{2})(?:-([a-z0-9-]+))?\.md', journal.name)
        if not match:
            continue
        key = 'memory/notes/' + journal.name
        first = next(iter(journal.read_text().splitlines()), '').strip()
        redirect = re.fullmatch(r'<!-- memory-redirect: (.+) -->', first)
        if redirect:
            destination = (journal.parent / redirect[1]).resolve()
            matches = [r for r in result if r['logical_source'] == key]
            if len(matches) != 1 or destination != Path(matches[0]['current_path']).resolve():
                raise ValueError('Unverified legacy redirect: ' + key)
            continue
        if key in identities:
            raise ValueError('Legacy and migrated copies coexist: ' + key)
        result.append({'logical_source': key, 'work_date': match[1],
                       'node': match[2] or 'default', 'source': journal.as_posix(),
                       'current_path': str(journal),
                       'source_hash': hashlib.sha256(journal.read_bytes()).hexdigest()})
    return result


def rollover(root, node, date, token, summary=None, handoff=None):
    require_lock(root, token)
    slug(node)
    dt.date.fromisoformat(date)
    layout = read(root / 'layout.json')
    if layout['version'] != 2:
        raise ValueError('Expected memory layout version 2')
    active = root / 'active' / node
    transaction = root / ('.rollover-' + node + '.json')
    next_dir = root / ('.next-' + node)
    if transaction.exists():
        state = read(transaction)
        if state['date'] != date:
            raise ValueError('Resume pending rollover date first: ' + state['date'])
    else:
        if active.exists():
            old = read(active / 'record.json')
            if old['node'] != node:
                raise ValueError('Active node mismatch')
            if old['work_date'] == date:
                return 'already current'
            if old['work_date'] > date:
                raise ValueError('Cannot roll memory backwards')
            if not summary or not summary.strip() or not handoff or not handoff.strip():
                raise ValueError('Finalize summary and provide a handoff before rollover')
            archive = root / 'history' / (old['work_date'] + '-' + node)
            if archive.exists():
                raise ValueError('Archive exists; refusing to overwrite')
        else:
            archive = None
            if (root / 'history' / (date + '-' + node)).exists():
                raise ValueError('This day is already archived; do not create a duplicate')
        if next_dir.exists():
            raise ValueError('Unfinished preparation exists; inspect before retrying')
        next_dir.mkdir()
        record = {'record_id': str(uuid.uuid4()), 'project': layout['project'],
                  'work_date': date, 'node': node,
                  'logical_source': f'memory/notes/{date}-{node}.md'}
        put(next_dir / 'record.json', record)
        (next_dir / 'index.md').write_text(f'# {date} — {node}\n\n## Summary\n\nProvisional; no changes recorded yet.\n\n## Handoff\n\n' + (handoff or 'No carry-forward recorded.') + '\n')
        (next_dir / 'journal.md').write_text(f'# {date}\n\n## Changes\n\n')
        # Do not embed relative links to a staging directory. Agent prepares handoff
        # links relative to the final active/<node>/ location.
        put(transaction, {'date': date, 'archive': str(archive.relative_to(root)) if archive else None,
                          'summary': summary, 'prior_index': (active / 'index.md').read_text() if active.exists() else None})
    state = read(transaction)
    archive = root / state['archive'] if state['archive'] else None
    if archive and active.exists() and not archive.exists():
        # Preserve all previous index text as context, including ownership/handoff.
        old_index = active / 'index.md'
        previous = state.get('prior_index') or old_index.read_text()
        old_index.write_text('# Final daily summary\n\n' + state['summary'] +
                             '\n\n## Prior working index\n\n' + previous)
        archive.parent.mkdir(parents=True, exist_ok=True)
        active.rename(archive)
    if not active.exists():
        active.parent.mkdir(parents=True, exist_ok=True)
        next_dir.rename(active)
    elif next_dir.exists():
        raise ValueError('Ambiguous rollover state; retained all files for inspection')
    transaction.unlink()
    return 'rolled over'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--memory', type=Path, required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('lock'); p.add_argument('--owner', required=True)
    p = sub.add_parser('unlock'); p.add_argument('--token', required=True)
    sub.add_parser('scan')
    p = sub.add_parser('rollover')
    p.add_argument('--node', required=True); p.add_argument('--date', required=True)
    p.add_argument('--token', required=True)
    p.add_argument('--summary-file', type=Path); p.add_argument('--handoff-file', type=Path)
    args = parser.parse_args(); root = args.memory.resolve()
    if not root.is_dir():
        parser.error('Memory directory does not exist')
    try:
        if args.command == 'lock': print(acquire(root, args.owner))
        elif args.command == 'unlock': release(root, args.token)
        elif args.command == 'scan':
            if (root / '.write-lock').exists() or list(root.glob('.rollover-*.json')):
                raise ValueError('Memory is being written or rolled over; retry discovery after handoff')
            found = records(root)
            # Detect journals changed during an unlocked read. This catches ordinary
            # overlapping edits; external editors still must honor the protocol.
            if (root / '.write-lock').exists() or list(root.glob('.rollover-*.json')) or any(
                hashlib.sha256(Path(r['current_path']).read_bytes()).hexdigest() != r['source_hash']
                for r in found
            ):
                raise ValueError('Memory changed during discovery; retry after handoff')
            print(json.dumps(found, indent=2))
        else:
            print(rollover(root, args.node, args.date, args.token,
                           args.summary_file.read_text() if args.summary_file else None,
                           args.handoff_file.read_text() if args.handoff_file else None))
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
