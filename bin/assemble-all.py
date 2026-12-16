"""Build the optional single-JAR distribution from Elide's resolved classpath."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile


artifacts = Path(".dev/artifacts/jar")
version = json.loads(subprocess.check_output(["elide", "project", "export"]))["version"]
library_name = f"imagej-{version}"
library = artifacts / library_name / (library_name + ".jar")
project_sources, = (artifacts / "sources").glob("*.jar")
classpath = json.loads(subprocess.check_output(
    ["elide", "classpath", "--json", "--offline", "main:runtime"]
))["main:runtime"]
runtime = [Path(entry) for entry in classpath if entry.endswith(".jar")]
sources = [jar.with_name(jar.stem + "-sources.jar") for jar in runtime]

output = artifacts / "all" / (library.stem + "-all.jar")
output.parent.mkdir(parents=True, exist_ok=True)
indices = ("META-INF/annotations/", "META-INF/json/", "META-INF/services/")
signatures = re.compile(r"META-INF/(?:[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)$", re.I)
with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
    stage = Path(temporary)
    subprocess.run([
        "elide", "java", "--", "-cp", os.pathsep.join(map(str, [library, *runtime])),
        "org.scijava.util.MetaInfCombiner", str(stage),
    ], check=True, stdout=subprocess.DEVNULL)

    # The first class on the resolved classpath wins. SciJava supplies merged
    # plugin indices and service descriptors for all of the component JARs.
    seen = set()
    with ZipFile(stage / output.name, "w", compression=ZIP_DEFLATED) as bundle:
        for jar in [library, *runtime, project_sources, *(p for p in sources if p.exists())]:
            with ZipFile(jar) as component:
                for entry in component.infolist():
                    name = entry.filename
                    if (entry.is_dir() or name.startswith(indices) or signatures.match(name)
                            or name.endswith("module-info.class") or name == "META-INF/INDEX.LIST"):
                        continue
                    if name in seen:
                        if re.fullmatch(r"(?:META-INF/)?(?:LICENSE|NOTICE|COPYING)(?:\..*)?", name, re.I):
                            name = f"META-INF/licenses/{jar.stem}/{Path(name).name}"
                        if name in seen:
                            continue
                    seen.add(name)
                    with component.open(entry) as src, bundle.open(name, "w") as dest:
                        if name == "META-INF/MANIFEST.MF":
                            main_section = src.read().split(b"\r\n\r\n", 1)[0]
                            dest.write(main_section + b"\r\nMulti-Release: true\r\n"
                                       b"Add-Opens: java.base/java.lang\r\n\r\n")
                        else:
                            shutil.copyfileobj(src, dest)
        for resource in sorted((stage / "META-INF").rglob("*")):
            if resource.is_file():
                with bundle.open(resource.relative_to(stage).as_posix(), "w") as dest:
                    dest.write(resource.read_bytes())
    (stage / output.name).replace(output)
print(output)
