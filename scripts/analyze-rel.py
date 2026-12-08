#!/usr/bin/env python3
"""Audita a estrutura e as tabelas de relocação de módulos REL do GameCube.

Uso:
  python3 scripts/analyze-rel.py caminho/para/REL...
  python3 scripts/analyze-rel.py pasta-com-rel/*.rel --json rel-audit.json

Não modifica os módulos e não contém dados do jogo.
"""
import argparse
import collections
import hashlib
import json
import os
import struct
import sys

END = 203
SECTION = 202
NOP = 201

def u32(data, offset):
    if offset < 0 or offset + 4 > len(data):
        raise ValueError(f"u32 fora do arquivo em 0x{offset:X}")
    return struct.unpack_from(">I", data, offset)[0]

def parse_rel(path):
    data = open(path, "rb").read()
    if len(data) < 0x4C:
        raise ValueError(f"{path}: arquivo menor que o cabeçalho REL")
    module_id = u32(data, 0x00)
    num_sections = u32(data, 0x0C)
    section_info = u32(data, 0x10)
    version = u32(data, 0x1C)
    bss_size = u32(data, 0x20)
    import_offset = u32(data, 0x28)
    import_size = u32(data, 0x2C)

    if num_sections > 4096 or section_info + num_sections * 8 > len(data):
        raise ValueError(f"{path}: tabela de seções inválida")
    if import_size % 8 or import_offset + import_size > len(data):
        raise ValueError(f"{path}: tabela de imports inválida")

    sections = []
    for idx in range(num_sections):
        raw_offset, size = struct.unpack_from(">II", data, section_info + idx * 8)
        offset = raw_offset & 0xFFFFFFFC
        executable = bool(raw_offset & 1)
        if offset and offset + size > len(data):
            raise ValueError(f"{path}: seção {idx} ultrapassa o arquivo")
        sections.append({
            "index": idx, "file_offset": offset, "executable": executable,
            "size": size, "bss": offset == 0 and size != 0
        })

    imports = []
    for pos in range(import_offset, import_offset + import_size, 8):
        imports.append(struct.unpack_from(">II", data, pos))

    streams = []
    type_counts = collections.Counter()
    import_counts = collections.Counter()
    for stream_index, (target_module, reloc_offset) in enumerate(imports):
        if reloc_offset + 8 > len(data):
            raise ValueError(f"{path}: relocation stream inválido em 0x{reloc_offset:X}")
        pos = reloc_offset
        stream_types = collections.Counter()
        count = 0
        while pos + 8 <= len(data):
            delta, reloc_type, section, addend = struct.unpack_from(">HBBI", data, pos)
            stream_types[reloc_type] += 1
            type_counts[reloc_type] += 1
            count += 1
            pos += 8
            if reloc_type == END:
                break
            if count > 2_000_000:
                raise ValueError(f"{path}: relocation stream sem terminador")
        else:
            raise ValueError(f"{path}: relocation stream truncado")
        if not stream_types[END]:
            raise ValueError(f"{path}: relocation stream sem R_DOLPHIN_END")
        streams.append({
            "target_module": target_module,
            "offset": reloc_offset,
            "records_including_markers": count,
            "types": {str(k): v for k, v in sorted(stream_types.items())}
        })
        import_counts[target_module] += count

    executable_bytes = sum(s["size"] for s in sections if s["executable"])
    initialized_bytes = sum(s["size"] for s in sections if s["file_offset"] != 0)
    bss_sections = [s for s in sections if s["bss"]]
    return {
        "file": os.path.basename(path),
        "size": len(data),
        "sha1": hashlib.sha1(data).hexdigest(),
        "module_id": module_id,
        "version": version,
        "section_count": num_sections,
        "executable_bytes": executable_bytes,
        "initialized_section_bytes": initialized_bytes,
        "bss_size": bss_size,
        "bss_sections": bss_sections,
        "sections": sections,
        "imports": streams,
        "relocation_records_including_markers": sum(type_counts.values()),
        "relocation_types": {str(k): v for k, v in sorted(type_counts.items())}
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", help="arquivos REL")
    parser.add_argument("--json", dest="json_path", help="salva relatório JSON")
    args = parser.parse_args()
    reports = [parse_rel(path) for path in args.files]
    for r in reports:
        print(f'{r["file"]}: id={r["module_id"]} version={r["version"]} '
              f'sections={r["section_count"]} code={r["executable_bytes"]} '
              f'initialized={r["initialized_section_bytes"]} BSS=0x{r["bss_size"]:X}')
        print(f'  SHA-1: {r["sha1"]}')
        for imp in r["imports"]:
            print(f'  imports module {imp["target_module"]}: '
                  f'{imp["records_including_markers"]} records incl. markers; '
                  f'types={imp["types"]}')
    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as f:
            json.dump(reports, f, indent=2)
            f.write("\\n")
        print(f"JSON salvo em {args.json_path}")

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, struct.error) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)
