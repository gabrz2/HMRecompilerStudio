#!/usr/bin/env python3
"""Apply opt-in tracing to gc-recomp's dynamic REL module synchronizer."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-gc-recomp-modules.py PATH/TO/backend/modules.cpp")

path = Path(sys.argv[1])
source = path.read_text()
if "#include <cstdlib>" not in source:
    source = source.replace("#include <cstdio>\n", "#include <cstdio>\n#include <cstdlib>\n", 1)

needle = """void sync() {
    const std::vector<std::uint32_t> list = module_list(guest_ram);
    const std::set<std::uint32_t> present(list.begin(), list.end());"""

replacement = """void sync() {
    const std::vector<std::uint32_t> list = module_list(guest_ram);
    if (std::getenv("GCRT_MODULE_TRACE")) {
        static std::vector<std::uint32_t> last_list;
        if (list != last_list) {
            gcrt::log("gcbe: module-list changed: %zu linked module(s)\\n", list.size());
            for (std::uint32_t info : list) {
                Module module;
                std::string trace_error;
                if (!read_linked_module(guest_ram, info, module, trace_error)) {
                    gcrt::log("gcbe: module-list entry %08x invalid: %s\\n", info, trace_error.c_str());
                    continue;
                }
                const std::uint64_t key = module_code_key(guest_ram, module);
                gcrt::log("gcbe: module id=%u info=%08x version=%u prolog=%08x epilog=%08x unresolved=%08x sections=%zu key=%016llx\\n",
                          module.id, module.info, module.version, module.prolog, module.epilog, module.unresolved,
                          module.sections.size(), static_cast<unsigned long long>(key));
            }
            last_list = list;
        }
    }
    const std::set<std::uint32_t> present(list.begin(), list.end());"""

if source.count(needle) != 1:
    raise SystemExit("Expected exactly one module sync preamble; upstream source changed.")
source = source.replace(needle, replacement, 1)
path.write_text(source)
print(f"Patched {path}: opt-in GCRT_MODULE_TRACE")
