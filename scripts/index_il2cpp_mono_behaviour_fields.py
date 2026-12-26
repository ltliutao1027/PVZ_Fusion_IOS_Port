#!/usr/bin/env python3
"""Join recovered MonoBehaviour identities to IL2CPP field-layout declarations.

This is a schema/evidence index only. IL2CPP native field offsets are not treated
as Unity serialized byte offsets and no serialized values are fabricated.
"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path('.')
RAW_REPORT = ROOT / 'unity-raw-object-index-report.json'
DUMP = ROOT / 'work/il2cpp-dump/dump.cs'
OUT = ROOT / 'unity-monobehaviour-il2cpp-field-schema-report.json'


def parse_dump(path):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    classes = {}
    namespace = ''
    i = 0
    declaration = re.compile(r'^\s*(?:(?:public|private|protected|internal|sealed|abstract|static|partial|new)\s+)*(class|struct)\s+([^:{]+?)(?:\s*:\s*([^/{]+?))?\s*(?:\{|// TypeDefIndex:|$)')
    field_line = re.compile(r'^\s*(.*?)\s+([^\s;=]+)\s*;\s*//\s*(0x[0-9A-Fa-f]+)\s*$')
    while i < len(lines):
        ns = re.match(r'^\s*//\s*Namespace:\s*(.*?)\s*$', lines[i])
        if ns:
            namespace = ns.group(1).strip()
            i += 1
            continue
        m = declaration.match(lines[i])
        if not m:
            i += 1
            continue
        kind, raw_name, raw_base = m.groups()
        name = raw_name.strip().split('<', 1)[0].strip()
        base = (raw_base or '').strip().split('<', 1)[0].strip()
        start = i
        depth = 0
        opened = False
        block = []
        while i < len(lines):
            line = lines[i]
            block.append(line)
            depth += line.count('{') - line.count('}')
            opened = opened or '{' in line
            i += 1
            if opened and depth <= 0:
                break
        fields = []
        in_fields = False
        pending_attributes = []
        for line in block:
            stripped = line.strip()
            if stripped.startswith('// Fields'):
                in_fields = True
                continue
            if stripped.startswith('// Properties') or stripped.startswith('// Methods'):
                in_fields = False
            if not in_fields:
                continue
            if stripped.startswith('[') and stripped.endswith(']'):
                pending_attributes.append(stripped)
                continue
            fm = field_line.match(line)
            if not fm:
                if stripped and not stripped.startswith('//'):
                    pending_attributes = []
                continue
            prefix, field_name, offset = fm.groups()
            modifiers = prefix.split()
            if any(x in modifiers for x in ('static', 'const')):
                pending_attributes = []
                continue
            visibility = next((x for x in ('public', 'private', 'protected', 'internal') if x in modifiers), 'private')
            serializable = (visibility == 'public' or any('SerializeField' in a or 'SerializeReference' in a for a in pending_attributes)) and 'readonly' not in modifiers
            fields.append({
                'name': field_name,
                'type': prefix.strip(),
                'native_offset': int(offset, 16),
                'visibility': visibility,
                'attributes': pending_attributes,
                'serialization_candidate': serializable,
            })
            pending_attributes = []
        if name:
            classes.setdefault((namespace, name), {
                'namespace': namespace, 'name': name, 'kind': kind,
                'base_type': base, 'fields': fields, 'line': start + 1,
            })
        namespace = ''
    return classes


def main():
    if not RAW_REPORT.is_file() or not DUMP.is_file():
        raise SystemExit('Missing raw-object report or Il2CppDumper dump.cs')
    raw = json.loads(RAW_REPORT.read_text(encoding='utf-8'))
    classes = parse_dump(DUMP)
    inventory = raw.get('direct_component_mono_behaviours', [])

    def inherited_fields(schema, seen=None):
        if schema is None:
            return []
        seen = set() if seen is None else seen
        key = (schema['namespace'], schema['name'])
        if key in seen:
            return []
        seen.add(key)
        base = schema.get('base_type', '')
        parent = classes.get((schema['namespace'], base)) or classes.get(('', base))
        if parent is None:
            candidates = [v for (ns, name), v in classes.items() if name == base]
            parent = candidates[0] if len(candidates) == 1 else None
        return inherited_fields(parent, seen) + list(schema.get('fields', []))

    records = []
    matched_objects = 0
    for item in inventory:
        script = item.get('script') or {}
        key = (script.get('m_Namespace') or '', script.get('m_ClassName') or '')
        schema = classes.get(key)
        if schema is None:
            candidates = [v for (ns, name), v in classes.items() if name == key[1]]
            schema = candidates[0] if len(candidates) == 1 else None
        if schema:
            matched_objects += 1
        fields = inherited_fields(schema) if schema else []
        records.append({
            'assets_file': item.get('assets_file'),
            'path_id': item.get('path_id'),
            'script_namespace': key[0],
            'script_class': key[1],
            'script_assembly': script.get('m_AssemblyName'),
            'byte_size': item.get('byte_size'),
            'schema_match': schema is not None,
            'schema_namespace': schema.get('namespace') if schema else None,
            'schema_base_type': schema.get('base_type') if schema else None,
            'il2cpp_declared_fields_including_bases': fields,
            'declared_field_count': len(fields),
            'public_field_candidate_count': sum(f['serialization_candidate'] for f in fields),
            'native_offsets_are_serialized_offsets': False,
            'read_mode': item.get('read_mode'),
        })
    class_counts = Counter((r['script_namespace'], r['script_class']) for r in records)
    matched_classes = sorted({(r['schema_namespace'], r['script_class']) for r in records if r['schema_match']})
    report = {
        'source': str(DUMP),
        'raw_object_report': str(RAW_REPORT),
        'direct_component_mono_behaviour_count': len(inventory),
        'schema_matched_object_count': matched_objects,
        'schema_unmatched_object_count': len(inventory) - matched_objects,
        'schema_matched_unique_class_count': len(matched_classes),
        'schema_unmatched_classes': [
            {'namespace': ns, 'class': name, 'object_count': count}
            for (ns, name), count in sorted(class_counts.items())
            if not any(r['schema_match'] and r['script_class'] == name and r['script_namespace'] == ns for r in records)
        ],
        'objects': records,
        'limitations': [
            'This joins MonoScript identities to IL2CPP native field declarations; it does not decode serialized MonoBehaviour payload bytes.',
            'IL2CPP native field offsets describe runtime object layout, not Unity serialized stream offsets.',
            'Public fields are only candidates; Unity serialization rules, SerializeField attributes, inheritance, and custom serializers require separate validation.',
        ],
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('direct_component_mono_behaviour_count','schema_matched_object_count','schema_unmatched_object_count','schema_matched_unique_class_count','schema_unmatched_classes')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
