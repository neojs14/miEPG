import argparse
from collections import defaultdict
from copy import deepcopy
import csv
from pathlib import Path
import xml.etree.ElementTree as ET


def add_aliases(guide: Path, mapping: Path, destination: Path) -> None:
    tree = ET.parse(guide)
    root = tree.getroot()
    if root.tag != 'tv':
        raise ValueError(f'{guide} is not an XMLTV guide')

    channels = {}
    programmes = defaultdict(list)
    for element in root:
        if element.tag == 'channel':
            channels.setdefault(element.attrib['id'], element)
        elif element.tag == 'programme':
            programmes[element.attrib['channel']].append(element)

    names = defaultdict(set)
    ids = {}
    missing = set()
    with mapping.open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source, delimiter='\t'):
            canonical = row['id_xmltv']
            alias = row['id_o_nombre_xtream']
            kind = row['tipo']
            if not canonical or not alias or kind not in {'id', 'nombre'}:
                raise ValueError(f'Invalid mapping: {row}')
            if canonical not in channels or not programmes[canonical]:
                missing.add(canonical)
                continue
            if kind == 'nombre':
                names[canonical].add(alias)
            elif alias != canonical and alias not in channels:
                if ids.setdefault(alias, canonical) != canonical:
                    raise ValueError(f'Ambiguous Xtream ID: {alias}')

    for canonical, aliases in names.items():
        channel = channels[canonical]
        existing = {tag.text for tag in channel.findall('display-name')}
        pos = len(channel.findall('display-name'))
        for alias in sorted(aliases - existing):
            display = ET.Element('display-name')
            display.text = alias
            channel.insert(pos, display)
            pos += 1

    insert_at = next((idx for idx, child in enumerate(root) if child.tag != 'channel'), len(root))
    for alias, canonical in ids.items():
        source = channels[canonical]
        channel = deepcopy(source)
        channel.set('id', alias)
        root.insert(insert_at, channel)
        insert_at += 1
        for programme in programmes[canonical]:
            copied = deepcopy(programme)
            copied.set('channel', alias)
            root.append(copied)

    temporary = destination.with_suffix(destination.suffix + '.tmp')
    tree.write(temporary, encoding='utf-8', xml_declaration=True)
    temporary.replace(destination)
    print(f'Added {len(ids)} Xtream IDs and {sum(map(len, names.values()))} display names.')
    if missing:
        print('No schedule from the source for: ' + ', '.join(sorted(missing)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Add Xtream aliases to an XMLTV guide.')
    parser.add_argument('guide', type=Path)
    parser.add_argument('mapping', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    add_aliases(args.guide, args.mapping, args.output or args.guide)
