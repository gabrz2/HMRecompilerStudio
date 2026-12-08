#!/usr/bin/env python3
"""Validate a gc-recomp GCBE code image against an expected GameCube DOL."""
import argparse
import hashlib
import pathlib
import struct
import sys

HEADER = struct.Struct("<4IQ20s9I")
FUNCTION = struct.Struct("<4I")
RELOC = struct.Struct("<2I")
MAGIC = 0x45424347
VERSION = 1
TRANSLATOR = 32


def fail(message):
    raise SystemExit("GCBE inválido: " + message)


def span(data, name, offset, size):
    if offset < HEADER.size or size < 0 or offset > len(data) or size > len(data) - offset:
        fail(f"intervalo {name} fora do arquivo: offset={offset}, size={size}.")
    return data[offset:offset + size]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blob", type=pathlib.Path)
    ap.add_argument("--dol-sha1", required=True)
    ap.add_argument("--flags", type=lambda x: int(x, 0), default=0)
    args = ap.parse_args()

    try:
        expected = bytes.fromhex(args.dol_sha1)
    except ValueError:
        fail("--dol-sha1 não é hexadecimal válido.")
    if len(expected) != 20:
        fail("--dol-sha1 precisa conter exatamente 40 dígitos hexadecimais.")

    try:
        data = args.blob.read_bytes()
    except OSError as exc:
        fail(f"não foi possível ler o blob: {exc}")
    if len(data) < HEADER.size:
        fail(f"cabeçalho truncado: {len(data)} bytes; esperado pelo menos {HEADER.size}.")

    (magic, version, flags, translator, dol_hash, sha1,
     function_count, import_count, reloc_count, code_size,
     functions_offset, imports_offset, relocs_offset, code_offset,
     file_size) = HEADER.unpack_from(data)

    if magic != MAGIC:
        fail(f"assinatura 0x{magic:08X}, esperada 0x{MAGIC:08X}.")
    if version != VERSION or translator != TRANSLATOR:
        fail(f"versão/tradutor incompatíveis: version={version}, translator={translator}.")
    if flags != args.flags:
        fail(f"flags={flags}, esperadas={args.flags}.")
    if sha1 != expected:
        fail("SHA-1 do DOL gravado no blob não corresponde ao main.dol GYWEE9.")
    if file_size != len(data):
        fail(f"file_size={file_size}, tamanho real={len(data)}.")

    if not (HEADER.size <= functions_offset <= imports_offset <= relocs_offset <= code_offset <= len(data)):
        fail("offsets das tabelas não estão em ordem ou estão fora do arquivo.")

    functions = span(data, "functions", functions_offset, function_count * FUNCTION.size)
    relocs = span(data, "relocs", relocs_offset, reloc_count * RELOC.size)
    code = span(data, "code", code_offset, code_size)
    import_bytes = data[imports_offset:relocs_offset]

    names = []
    pos = 0
    for index in range(import_count):
        end = import_bytes.find(b"\0", pos)
        if end < 0:
            fail(f"nome de importação {index} sem terminador NUL antes da tabela de relocations.")
        try:
            names.append(import_bytes[pos:end].decode("utf-8"))
        except UnicodeDecodeError:
            fail(f"nome de importação {index} não é UTF-8.")
        pos = end + 1
    if any(import_bytes[pos:]):
        fail("bytes extras inesperados entre imports e relocations.")

    previous_start = -1
    for index in range(function_count):
        start, end, code_off, code_len = FUNCTION.unpack_from(functions, index * FUNCTION.size)
        if start >= end or start < previous_start:
            fail(f"função {index} tem intervalo inválido ou não ordenado.")
        if code_off > code_size or code_len > code_size - code_off:
            fail(f"código da função {index} fora da seção de código.")
        previous_start = start

    for index in range(reloc_count):
        offset, imported = RELOC.unpack_from(relocs, index * RELOC.size)
        if imported >= import_count or offset > code_size or 8 > code_size - offset:
            fail(f"relocação {index} aponta para código/importação fora dos limites.")

    print(f"GCBE válido: {len(data)} bytes")
    print(f"Funções: {function_count}; imports: {import_count}; relocations: {reloc_count}")
    print(f"Código ARM64: {len(code)} bytes; flags={flags}; translator={translator}")
    print(f"DOL SHA-1: {sha1.hex()}")
    print(f"GCBE SHA-256: {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
