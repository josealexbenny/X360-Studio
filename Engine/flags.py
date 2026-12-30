"""Read configuration and actual generated-source compiler options without running CMake."""
from pathlib import Path
import re, collections
def read_flags(path):
    root=Path(path)
    for d in (root, root/'build', root/'build-ios', root/'local/build-ios'):
        if (d/'build.ninja').is_file() or (d/'CMakeCache.txt').is_file():
            break
    else: return {}
    result={'directory':str(d)}
    cache=d/'CMakeCache.txt'
    if cache.is_file():
        for line in cache.read_text(errors='replace').splitlines():
            m=re.match(r'(CMAKE_BUILD_TYPE|REXGLUE_RECOMP_OPTIMIZATION|CMAKE_OSX_DEPLOYMENT_TARGET|REXGLUE_RECOMP_DEBUG_INFO):[^=]*=(.*)',line)
            if m: result[m[1]]=m[2]
    graph=d/'build.ninja'
    counts=collections.Counter()
    if graph.is_file():
        pending=False
        with graph.open(errors='replace') as f:
            for line in f:
                if line.startswith('build '):
                    pending=('.cpp.o:' in line and ('_recomp.' in line or '_ios_cpu.dir/' in line or '/generated/default/' in line))
                elif pending and line.lstrip().startswith('FLAGS ='):
                    opt=re.findall(r'(?:^|\s)-(O[0-9szg]|Ofast)(?=\s|$)',line)
                    counts[opt[-1] if opt else 'unknown']+=1
                    pending=False
    result['compiler_flags']=dict(counts)
    return result
