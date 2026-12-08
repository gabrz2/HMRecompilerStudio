#!/usr/bin/env python3
"""Auditoria estrutural e de relocações dos módulos REL GameCube.

Exemplo:
  python3 analyze-rel.py wlp0.rel wlp1.rel wlp2.rel --dol main.dol --json rel-audit.json
  python3 analyze-rel.py HM-REL-Modules.zip --dol main.dol

O script não modifica os arquivos de entrada.
"""
import argparse
import collections
import hashlib
import json
import os
import struct
import sys
import zipfile

END, SECTION, NOP = 203, 202, 201
WIDTH = {1:4, 2:4, 3:2, 4:2, 5:2, 6:2, 7:4, 8:4, 9:4, 10:4, 11:4, 12:4, 13:4}

def u32(data, off):
    if off < 0 or off + 4 > len(data):
        raise ValueError(f"u32 fora do arquivo em 0x{off:X}")
    return struct.unpack_from(">I", data, off)[0]

def parse_dol(path):
    data = open(path, "rb").read()
    if len(data) < 0x100:
        raise ValueError("Cabeçalho DOL truncado")
    segments = []
    for i in range(18):
        addr, size = u32(data, 0x48+i*4), u32(data, 0x90+i*4)
        if size:
            segments.append((addr, addr+size, "text" if i < 7 else "data", i))
    bss, bss_size = u32(data, 0xD8), u32(data, 0xDC)
    if bss_size:
        segments.append((bss, bss+bss_size, "bss", "bss"))
    return {"sha1":hashlib.sha1(data).hexdigest(),"segments":segments}

def parse_rel(path):
    data = open(path, "rb").read()
    if len(data) < 0x4C:
        raise ValueError(f"{path}: cabeçalho REL v3 truncado")
    h = {
        "module_id":u32(data,0x00),"num_sections":u32(data,0x0C),
        "section_info":u32(data,0x10),"version":u32(data,0x1C),
        "bss_size":u32(data,0x20),"rel_offset":u32(data,0x24),
        "imp_offset":u32(data,0x28),"imp_size":u32(data,0x2C),
        "prolog_section":data[0x30],"epilog_section":data[0x31],
        "unresolved_section":data[0x32],"bss_section_field_on_disk":data[0x33],
        "prolog_offset":u32(data,0x34),"epilog_offset":u32(data,0x38),
        "unresolved_offset":u32(data,0x3C),"align":u32(data,0x40),
        "bss_align":u32(data,0x44),"fix_size":u32(data,0x48)
    }
    if h["version"] not in (1,2,3):
        raise ValueError(f"{path}: versão REL desconhecida {h['version']}")
    if h["num_sections"] > 4096 or h["section_info"]+h["num_sections"]*8 > len(data):
        raise ValueError(f"{path}: tabela de seções inválida")
    if h["imp_size"] % 8 or h["imp_offset"]+h["imp_size"] > len(data):
        raise ValueError(f"{path}: tabela de imports inválida")

    sections=[]
    for i in range(h["num_sections"]):
        raw,size=struct.unpack_from(">II",data,h["section_info"]+8*i)
        off=raw & 0xFFFFFFFC
        if off and off+size>len(data):
            raise ValueError(f"{path}: seção {i} ultrapassa o arquivo")
        sections.append({"index":i,"offset":off,"size":size,
                         "executable":bool(raw&1),"bss":off==0 and size>0})

    bss_sections=[s for s in sections if s["bss"]]
    exec_sections=[s for s in sections if s["executable"] and not s["bss"]]
    initialized_data_sections=[s for s in sections if s["offset"] and not s["executable"]]
    bss_total=sum(s["size"] for s in bss_sections)
    structural_errors=[]
    if bss_total != h["bss_size"]:
        structural_errors.append(f"{path}: soma das seções BSS ({bss_total}) difere do bss_size do cabeçalho ({h['bss_size']})")
    # gc-recomp converts linked REL sections to a synthetic DOL: max 7 executable and 11 initialized-data sections.
    # BSS is supplied separately to the DOL builder and is not counted as initialized data.
    if len(exec_sections) > 7:
        structural_errors.append(f"{path}: {len(exec_sections)} seções executáveis excedem o limite runtime 7")
    if len(initialized_data_sections) > 11:
        structural_errors.append(f"{path}: {len(initialized_data_sections)} seções de dados excedem o limite runtime 11")

    imports=[struct.unpack_from(">II",data,p)
             for p in range(h["imp_offset"],h["imp_offset"]+h["imp_size"],8)]
    streams,relocations,types,errors=[],[],collections.Counter(),list(structural_errors)
    for target,reloc_offset in imports:
        if reloc_offset+8>len(data):
            raise ValueError(f"{path}: stream inválido em 0x{reloc_offset:X}")
        p,source_section,patch_offset=reloc_offset,None,0
        counts=collections.Counter()
        real=nops=section_markers=0
        ended=False
        unknown=[]
        while p+8<=len(data):
            delta,typ,section,addend=struct.unpack_from(">HBBI",data,p)
            rec_pos=p
            p+=8
            counts[typ]+=1
            types[typ]+=1
            if typ==END:
                ended=True
                break
            if typ==SECTION:
                source_section,patch_offset=section,0
                section_markers+=1
                if source_section>=len(sections):
                    errors.append(f"{path}: SECTION escolheu seção de origem inválida {source_section}")
                continue
            if typ==NOP:
                patch_offset+=delta
                nops+=1
                continue
            patch_offset+=delta
            real+=1
            width=WIDTH.get(typ,4)
            if typ not in WIDTH:
                unknown.append(typ)
            if source_section is None:
                errors.append(f"{path}: relocação antes de SECTION em 0x{rec_pos:X}")
            elif source_section<len(sections) and patch_offset+width>sections[source_section]["size"]:
                errors.append(f"{path}: patch fora da seção {source_section} em 0x{patch_offset:X}")
            relocations.append({"target_module":target,"source_section":source_section,
                                "patch_offset":patch_offset,"type":typ,
                                "target_section":section,"addend":addend})
        if not ended:
            errors.append(f"{path}: stream do módulo {target} sem END")
        streams.append({"target_module":target,"offset":reloc_offset,
                        "records":sum(counts.values()),"relocations":real,"nops":nops,
                        "section_markers":section_markers,"end_markers":counts[END],
                        "types":dict(sorted(counts.items())),"unknown_types":sorted(set(unknown))})

    return {"file":os.path.basename(path),"size":len(data),
            "sha1":hashlib.sha1(data).hexdigest(),**h,"sections":sections,
            "imports":streams,"relocations":relocations,
            "bss_sections":bss_sections,"bss_section_field_on_disk":h["bss_section_field_on_disk"],
            "executable_section_count":len(exec_sections),
            "initialized_data_section_count":len(initialized_data_sections),
            "bss_section_count":len(bss_sections),
            "type_counts":dict(sorted(types.items())),"records":sum(types.values()),
            "relocation_entries":sum(v for t,v in types.items() if t not in (END,SECTION,NOP)),
            "errors":errors}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files",nargs="+",help="arquivos REL ou ZIP de módulos")
    ap.add_argument("--dol",help="main.dol para validar imports contra endereços DOL")
    ap.add_argument("--json",dest="json_path",help="exportar auditoria JSON")
    args=ap.parse_args()
    paths=[]
    for path in args.files:
        if path.lower().endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    if name.lower().endswith(".rel"):
                        dest=f"/tmp/{os.path.basename(name)}"
                        with open(dest,"wb") as f:
                            f.write(z.read(name))
                        paths.append(dest)
        else:
            paths.append(path)
    dol=parse_dol(args.dol) if args.dol else None
    reports=[parse_rel(path) for path in paths]
    by_id={r["module_id"]:r for r in reports}
    errors=[]
    for r in reports:
        errors.extend(r["errors"])
        for rel in r["relocations"]:
            target,section,addend=rel["target_module"],rel["target_section"],rel["addend"]
            if target==0 and dol:
                if not any(lo<=addend<hi for lo,hi,_,_ in dol["segments"]):
                    errors.append(f"{r['file']}: destino DOL 0x{addend:X} fora das seções/BSS")
            elif target in by_id:
                target_sections=by_id[target]["sections"]
                if section>=len(target_sections):
                    errors.append(f"{r['file']}: módulo destino {target}, seção {section} inexistente")
                elif addend>target_sections[section]["size"]:
                    errors.append(f"{r['file']}: addend 0x{addend:X} ultrapassa seção {section} do módulo {target}")
            elif target!=0:
                errors.append(f"{r['file']}: módulo destino {target} não foi fornecido para auditoria")

    for r in reports:
        executable=sum(s["size"] for s in r["sections"] if s["executable"])
        initialized=sum(s["size"] for s in r["sections"] if s["offset"])
        print(f"{r['file']}: id={r['module_id']} v{r['version']} size={r['size']} sections={r['num_sections']}")
        print(f"  executável={executable} inicializado={initialized} BSS={r['bss_size']} SHA-1={r['sha1']}")
        print(f"  seções carregáveis: executáveis={r['executable_section_count']} dados={r['initialized_data_section_count']} BSS={r['bss_section_count']}")
        print(f"  BSS header={r['bss_size']} soma das seções={sum(s['size'] for s in r['bss_sections'])}; byte 0x33 no arquivo={r['bss_section_field_on_disk']} (índice runtime após OSLink)")
        print(f"  registros={r['records']} relocations reais={r['relocation_entries']} tipos={r['type_counts']}")
        for imp in r["imports"]:
            print(f"  importa módulo {imp['target_module']}: registros={imp['records']} relocations={imp['relocations']} NOP={imp['nops']} SECTION={imp['section_markers']} END={imp['end_markers']}")
    print("Dependências entre RELs:")
    for r in reports:
        deps=sorted({s["target_module"] for s in r["imports"] if s["target_module"] not in (0,r["module_id"])})
        print(f"  {r['file']} -> {[by_id[d]['file'] for d in deps if d in by_id]}")
    print(f"TOTAL: registros={sum(r['records'] for r in reports)} relocations reais={sum(r['relocation_entries'] for r in reports)} erros={len(errors)}")
    for error in errors:
        print("ERRO:",error)
    if args.json_path:
        with open(args.json_path,"w",encoding="utf-8") as f:
            json.dump({"dol":dol,"modules":reports,"validation_errors":errors},f,indent=2)
    return 1 if errors else 0

if __name__=="__main__":
    sys.exit(main())
