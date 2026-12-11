# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Wave 65 fetal shunts, adapted from the Wave 59 DIG-ENTERIC author."""
from datetime import datetime,timezone
from hashlib import sha256
from math import cos,pi,sin,sqrt,exp
from pathlib import Path
from shutil import copyfile
from struct import unpack_from
from time import sleep
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict, deque, Counter
from itertools import product
import io,json,os,subprocess,re,sys
from shunts import shapes
from crossings import surface_pair_screen

HERE = Path(__file__).resolve().parent
SYNTH = Path(r"C:\github\synth\target-prod\debug\synth.exe")
SYNTH_SHA = "8f482ddbda9bf10644d927b88e6f6a25159f6f4ace2f8bcd087a06382a177e04"
JOB = "FETAL-MID"
PRODUCER = "w65-p5-fetal-mid-late-shunts"
NS = "https://schema.qualiadb.org/medical-atlas#"
ASSET_IRI = "urn:qualia:anatomy:medical-atlas:development:fetal:human-fetal-ga20-to-ga36-cardiorespiratory-ductus-arteriosus-foramen-ovale-and-umbilical-circulation:r2"
SLUG = ASSET_IRI.split(":")[-2]
RUN = os.environ.get("FETAL_CANDIDATE", "canonical")
WALL = ASSET_IRI + "#cardiovascular-hepatic-tissue"
RIGHTS = "Copyright (c) 2026 Timothy Charles Holborn"
LICENSE = "CC BY-NC-ND 4.0"
LICENSE_IRI = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
HEADER = f"# {RIGHTS}\n# {LICENSE} {LICENSE_IRI}\n"
VAULT_FMA = Path(r"C:\github\ontology\biomedical\FMA\fma.q42")
VAULT_UBERON = Path(r"C:\github\ontology\biomedical\uberon\uberon.q42")
NAMED_CAVITY_FRAGMENTS = (
    "#foramen-ovale-interatrial-shunt-lumen",
    "#ductus-arteriosus-aortopulmonary-lumen",
    "#ductus-venosus-umbilical-conduit-lumen",
)
CAVITIES = [ASSET_IRI + part for part in NAMED_CAVITY_FRAGMENTS]
PLANES = (
    ("oblique-foramen-ovale-septal-throat", (0.9975640503,0,0.0697564737,0), 0, "Oblique foramen ovale plane at the interatrial septal throat"),
    ("offset-sagittal-ductus-arteriosus-arch", (1,0,0,-.026), 1, "Offset sagittal ductal arch and aortic junction"),
    ("coronal-ductus-venosus", (0,0,1,.022), 2, "Coronal ductus venosus through the dorsal hepatic segment"),
)
FO_CONTROL = ("four-chamber-foramen-ovale", (0,0,1,0), "Four-chamber view with foramen ovale; morphology control")
ROSTER = (FO_CONTROL[0], "sagittal-ductus-arteriosus-arch", PLANES[2][0])
EXACT_CONTROLS = (
    (FO_CONTROL[0], FO_CONTROL[1], PLANES[0][0]),
    (ROSTER[1], (1,0,0,-.027), PLANES[1][0]),
)
SECTION_ANGLES = (86,0,0)
SECTION_REASONS = (
    "Rule 9a: four-chamber plane includes ventricular lumens; a 4-degree rotation from sagittal isolates the interatrial throat.",
    "Rule 9a: the nominal arch sagittal plane cuts disconnected proximal trunk and ductal contours; translation by 1 mm isolates one continuous ductal contour.",
    "Prescribed coronal orientation across the dorsal intrahepatic ductus.",
)
REFERENCES = (
    ("heart",7088,"Heart","0000948","heart"),
    ("umbilical-vein",70317,"Umbilical vein","0002066","umbilical vein"),
    ("ductus-venosus",71007,"Ductus venosus","0002083","ductus venosus"),
)
ADDITIONAL_UBERON = (
    ("foramen-ovale", "0004754", "foramen ovale of heart"),
    ("ductus-arteriosus", "0005440", "ductus arteriosus"),
)
SOURCES = (
    ("https://pubmed.ncbi.nlm.nih.gov/11273994/",2001,"Color Doppler study of 222 fetuses from gestational weeks 13 to 41, including FO and DA distribution."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC483659/",1994,"Echocardiography in 38 fetuses from gestational weeks 18 to 37; aorta, pulmonary artery, ductus arteriosus, and estimated FO flow."),
    ("https://pmc.ncbi.nlm.nih.gov/articles/PMC8101195/",2021,"Human Doppler and spatiotemporal correlation study of the fetal FO."),
    ("https://journals.physiology.org/doi/full/10.1152/ajpheart.2000.279.3.H1256",2000,"Color Doppler study of umbilical and ductus venosus flow in 137 fetuses from gestational weeks 20 to 38."),
)

OVERLAY_INPUTS = (
    ("source.vibe","vibe","authoring/source.vibe"), ("element.n3","n3","semantics/element.n3"),
    ("element.q42","q42","semantics/element.q42"), (f"{SLUG}.q42","q42",f"semantics/{SLUG}.q42"),
    ("element.shacl.ttl","ttl","semantics/element.shacl.ttl"), ("element.shex","shex","semantics/element.shex"),
    ("partonomy-rules.n3","n3","semantics/partonomy-rules.n3"), ("rights/authorship.n3","n3","rights/authorship.n3"),
    ("manifest.q42.yaml","yaml","manifest.q42.yaml"), ("species.md","md","species.md"),
)
def heartbeat():
    folder = HERE / RUN
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"heartbeat.txt").write_text(HEADER+datetime.now(timezone.utc).isoformat()+"\n",encoding="utf-8")

def package_dir():
    return HERE/RUN



def assemble_vibe(name, keys):
    parts = ",".join(f'{{key: "{key}", mesh: {key}}}' for key in keys)
    return f'let {name} = capability.invoke("hypermedia.manifold.sweep_assembly_profile", {{title: "{name}", parts: [{parts}]}});'

def sculpt_vibe():
    rows = [HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    bodies, welded = shapes()
    for key, rings in bodies.items():
        rows.append(loft_invoke(key, vibe_sections(rings)))

    for key, parts in welded.items():
        names = []
        for i,(rings,samples) in enumerate(parts):
            name = f"{key}_patch_{i}"
            rows.append(loft_invoke(name, vibe_sections(rings), caps=False, samples=samples))
            if samples == 1:
                clean = name + "_clean"
                rows.append(f'let {clean} = capability.invoke("hypermedia.manifold.realize_instances", {{instances: {{prototype: {name}, points: [[0,0,0]]}}}});')
                name=clean
            names.append(name)
        rows.append(assemble_vibe(key+"_parts", names))
        rows.append(f'let {key} = capability.invoke("hypermedia.manifold.realize_instances", {{instances: {{prototype: {key}_parts.mesh, points: [[0,0,0]]}}}});')
    rows.extend((
        difference_invoke("heart_atria", "epicardium", "atrial_cast"),
        difference_invoke("heart_right", "heart_atria", "right_ventricular_cast"),
        difference_invoke("heart", "heart_right", "left_ventricular_cast"),
        difference_invoke("aortopulmonary_arch", "ductal_wall", "ductal_cast"),
        difference_invoke("liver", "hepatic_tissue", "venous_cast"),
        assemble_vibe("registered", ("heart", "aortopulmonary_arch", "liver")),
        'let wall_mesh = capability.invoke("hypermedia.manifold.realize_instances", {instances: {prototype: registered.mesh, points: [[0,0,0]]}});',
        assemble_vibe("four_chamber_cast", ("atrial_cast", "right_ventricular_cast", "left_ventricular_cast")),
    ))
    return "\n".join(rows)+"\n"

# Each local refinement covers its conduit and tissue rim. Every decoded field
# is still checked for spurious bridges in the shared anatomical model.
REFINEMENT_BOUNDS = (
    [[-.017,-.003,-.012],[.019,.017,.013]],
    [[.014,.013,-.026],[.044,.045,.019]],
    [[.004,-.058,-.030],[.018,-.028,-.009]],
)


FIELD_PADDINGS = (.003,.004,.003)


def seal_invoke(name, lumen_iri):
    index=CAVITIES.index(lumen_iri)
    resolution = 56 if index == 0 else 48
    bounds=json.dumps(REFINEMENT_BOUNDS[index])
    padding=f"{FIELD_PADDINGS[index]:.3f}"
    return f"""let {name} = capability.invoke("hypermedia.manifold.seal_sdf_brick_10d", {{
     mesh: wall_mesh, entity_iri: "{ASSET_IRI}", wall_iri: "{WALL}", lumen_iri: "{lumen_iri}",
     resolution: {resolution}, padding: {padding}, narrow_band_voxels: 4.0, refinement_bounds: {bounds}
}});"""


def compile_mesh(variable, mesh, entity):
    return f'let {variable} = capability.invoke("hypermedia.manifold.compile_10d", {{mesh: {mesh}, entity_iri: "{ASSET_IRI}#{entity}"}});'

def file_bank(rows, entries):
    return "\n".join(rows) + "\nlet mut asset = {files: [\n" + ",\n".join(
        f'{{key: "{key}", resource: {handle}}}' for key,handle in entries.items()
    ) + "\n]};\n"

def preflight(vibe):
    forbidden = r'seal_leaf_assembly_10d|compile_vertebrate_anatomy_10d|import_mesh|fovea_cutter|op\s*:\s*"union"|scale\s*:\s*\[\s*-1'
    if re.search(forbidden,vibe) or re.search(r'anatomy-wave65-[^/"]*\.q42',vibe):
        raise ValueError("Generated Vibe failed native operation and locality preflight")

def fo_regression_area(week):
    return -87.26 + 6.63*week - .07*week*week


def fo_stage_profiles(week):
    """Scale only the septal isthmus of the standalone atrial teaching cast."""
    factor=sqrt(fo_regression_area(week)/fo_regression_area(27))
    stations=shapes()[0]["atrial_cast"]
    weights=[0,0,0,.08,.58,1,1,.7,.28,.05,0,0]
    result=[]
    for ring,weight in zip(stations,weights):
        cy=sum(p[1] for p in ring)/len(ring)
        cz=sum(p[2] for p in ring)/len(ring)
        scale=1+(factor-1)*weight
        result.append([(x,cy+scale*(y-cy),cz+scale*(z-cz)) for x,y,z in ring])
    return result


def overlay_vibe(index=None):
    rows = [sculpt_vibe()]
    entries = {}
    if index is None:
        for out, mesh in (
            ("anatomy", "wall_mesh"), ("four-chamber-cast", "four_chamber_cast.mesh"),
            ("aortopulmonary-cast", "ductal_cast"), ("aortopulmonary-exterior", "ductal_wall"), ("umbilicocaval-cast", "venous_cast"),
            ("atrial-cast", "atrial_cast"), ("right-ventricular-cast", "right_ventricular_cast"),
            ("left-ventricular-cast", "left_ventricular_cast"),
        ):
            name = "compiled_" + out.replace("-", "_")
            rows.append(compile_mesh(name, mesh, out))
            entries[f"{out}.10d"] = name
        rows.append('let section_heart = capability.invoke("hypermedia.manifold.bisect_plane", {mesh: heart, plane_origin: [0,0,0], plane_normal: [0,0,1], fill_cap: false});')
        rows.append(compile_mesh("four_chamber_section", "section_heart", FO_CONTROL[0]))
        entries[f"controls/{FO_CONTROL[0]}.10d"] = "four_chamber_section"
        rows.append('let section_arch = capability.invoke("hypermedia.manifold.bisect_plane", {mesh: aortopulmonary_arch, plane_origin: [0.027,0,0], plane_normal: [1,0,0], fill_cap: false});')
        rows.append(compile_mesh("ductal_arch_control", "section_arch", ROSTER[1]))
        entries[f"controls/{ROSTER[1]}.10d"] = "ductal_arch_control"
        for week in (20,36):
            cast_name=f"ga{week}_fo_cast"
            rows.append(loft_invoke(cast_name,vibe_sections(fo_stage_profiles(week))))
            rows.append(compile_mesh(f"compiled_{cast_name}",cast_name,f"ga{week}-fo-aperture-teaching-cast"))
            entries[f"stages/ga{week}-fo-aperture-teaching-cast.10d"]=f"compiled_{cast_name}"
    else:
        name = NAMED_CAVITY_FRAGMENTS[index][1:]
        rows.append(seal_invoke("sealed", CAVITIES[index]))
        entries.update({f"{name}.10d":"sealed.asset", f"{name}.sdfb":"sealed.field"})
        key, plane, _, _ = PLANES[index]
        rows.append(f'let cut = capability.invoke("hypermedia.manifold.configure_interactive_cutaway", {{source: sealed.asset, plane_abcd: [{",".join(map(fmt,plane))}]}});')
        entries[f"sections/{key}.json"] = "cut.descriptor"
        if index == 0:
            joints = []
            for i, iri in enumerate([ASSET_IRI+"#fetal-cardiovascular-root", *CAVITIES,
                                     *(ASSET_IRI+"#"+x for x in ("septum-primum","pulmonary-trunk","descending-aorta","portal-sinus","terminal-ivc"))]):
                parent = "parent: 0," if i else ""
                joints.append(f"""{{iri: "{iri}", {parent} swing_twist_rad: [0,0,0,0],
        solver_regime: 0, cortical_bmd_mg_cm3: 0, trabecular_bv_tv: 0, bone_length_m: 0.01,
        segment_mass_kg: 0.001, epistemic_tier: 6, observation_method: 0, confidence_q8: 0,
        flags: 0, provenance_assertion_idx: 0}}""")
            rows.append('let rigged = capability.invoke("hypermedia.kinetics.compile_skl2_rig", '
                        '{source: sealed.asset, joints: ['+ ",".join(joints) + ']});')
            entries.update({f"{SLUG}.10d":"rigged.container_10d",f"{SLUG}.sdfb":"sealed.field"})
    vibe = file_bank(rows,entries)
    preflight(vibe)
    return vibe,entries

def run_native_source(folder,vibe):
    write_text(folder/"source.vibe",vibe)
    preflight((folder/"source.vibe").read_text(encoding="utf-8"))
    hmc = folder/"source-leaf.hmc"
    if not hmc.exists():
        native(folder,["produce","--profile","files","--quality-profile","production16",
            "--source",folder/"source.vibe","--out",hmc,"--export-dir",folder/"export"],
            folder/"produce.log")
    return folder/"export"

def probe():
    folder = package_dir() / "geometry"
    export = run_native_source(folder, overlay_vibe()[0])
    for key in ("anatomy", "atrial-cast", "aortopulmonary-cast", "umbilicocaval-cast", f"controls/{FO_CONTROL[0]}", f"controls/{ROSTER[1]}"):
        leaf = export / f"{key}.10d"
        if not (folder/f"{key}-preview").exists():
            native(folder, ["preview", "--asset", leaf, "--out", folder/f"{key}-preview"], folder/f"{key}-preview.log")

def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def pin(path, expected=None):
    actual = sha(path)
    if expected and actual != expected:
        raise SystemExit(f"digest mismatch {path}\n expected {expected}\n actual   {actual}")
    return {"path": Path(path).as_posix(), "sha256": actual, "bytes": Path(path).stat().st_size}

def write_text(path, text, overwrite=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        prior = path.read_text(encoding="utf-8")
        if prior != text and not overwrite:
            raise SystemExit(f"refusing to overwrite differing {path}")
        if prior == text:
            return pin(path)
    path.write_text(text, encoding="utf-8", newline="\n")
    return pin(path)

def write_json(path, doc, overwrite=False):
    return write_text(path, json.dumps(doc, indent=2, ensure_ascii=False) + "\n", overwrite=overwrite)

def fmt(value):
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    if text == "-0":
        return "0"
    return text

def vibe_sections(rings):
    rows = []
    for ring_pts in rings:
        body = ",".join("[" + ",".join(fmt(axis) for axis in point) + "]" for point in ring_pts)
        rows.append("[" + body + "]")
    return ",\n".join(rows)

def loft_invoke(name, sections, interpolation="cubic", caps=True, samples=2):
    return f"""let {name} = capability.invoke("hypermedia.manifold.loft", {{
    sections: [
{sections}
    ],
    interpolation: "{interpolation}",
    samples: {samples},
    caps: {str(caps).lower()}
}});"""

def difference_invoke(name, a, b):
    return f"""let {name} = capability.invoke("hypermedia.manifold.boolean_3d", {{
    a: {a}, b: {b}, op: "difference"
}});"""

def identity_from_10d(path):
    data = Path(path).read_bytes()
    if data[:6] != b"10d\0\2\0":
        raise SystemExit(f"not a v2 10d: {path}")
    table, count = unpack_from("<II", data, 56)
    sections = {}
    for j in range(count):
        row = table + 24 * j
        kind = data[row]
        offset, size = unpack_from("<II", data, row + 4)
        sections[kind] = data[offset : offset + size]
    mid = sections.get(15, b"")
    fields = {}
    for j in range(112, len(mid), 48):
        kind = unpack_from("<H", mid, j + 8)[0]
        section = unpack_from("<I", mid, j + 20)[0]
        offset, size = unpack_from("<QQ", mid, j + 28)
        fields.setdefault(kind, []).append(sections.get(section, b"")[offset : offset + size])
    holo = fields.get(0x306, [b""])[0]
    sdfb = fields.get(0x307, [b""])[0]
    cbld = fields.get(0x305, [b""])[0]
    mesh = sections.get(1, b"")
    mesh_vertices = unpack_from("<I", mesh, 4)[0] if len(mesh) >= 12 else 0
    mesh_triangles = unpack_from("<I", mesh, 8)[0] if len(mesh) >= 12 else 0
    blob = data
    return {
        "sha256": sha256(data).hexdigest(),
        "archetype_entity_id": mid[16:32].hex() if len(mid) >= 32 else None,
        "bytes": len(data),
        "typed": {f"0x{kind:03x}": len(payloads) for kind, payloads in sorted(fields.items())},
        "section_types": {f"0x{kind:02x}": len(payload) for kind, payload in sorted(sections.items())},
        "has_sdfb": 0x307 in fields or 24 in sections,
        "has_holo": 0x306 in fields and holo[:4] == b"HOLO",
        "has_cbld": 0x305 in fields,
        "has_aref": 0x301 in fields,
        "has_iovr": 0x302 in fields,
        "has_inst": 0x303 in fields,
        "has_skl2": 0x10 in sections,
        "holo_magic": holo[:4].decode("ascii", errors="replace") if holo else None,
        "sdfb_magic": sdfb[:4].decode("ascii", errors="replace") if sdfb else (
            sections.get(24, b"")[:4].decode("ascii", errors="replace") if 24 in sections else None
        ),
        "cbld_magic": cbld[:4].decode("ascii", errors="replace") if cbld else None,
        "inline_mesh": 1 in sections,
        "mesh_vertex_count": mesh_vertices,
        "mesh_triangle_count": mesh_triangles,
    }

def gpu_busy(text):
    lowered = (text or "").lower()
    return any(
        token in lowered
        for token in (
            "gpu busy",
            "gpu is busy",
            "device busy",
            "resource busy",
            "slot busy",
            "in use by another",
            "vk_error_device_lost",
            "vk_not_ready",
            "failed to create device",
            "queue is busy",
        )
    )

def native(cwd, args, log=None, timeout=3600, check=True, gpu=False):
    heartbeat()
    if sha(SYNTH) != SYNTH_SHA:
        raise SystemExit("synth.exe digest is not 0.0.41.21")
    env = os.environ.copy()
    env["SYNTH_INPUT_ROOT"] = r"C:\github"
    env["SYNTH_OUTPUT_ROOT"] = str(HERE)
    command = [str(SYNTH), *map(str, args)]
    delays = (0, 120, 180) if gpu else (0,)
    last = None
    for attempt, delay in enumerate(delays):
        heartbeat()
        if delay:
            sleep(delay)
        if log is None:
            result = subprocess.run(
                command, cwd=cwd, env=env, timeout=timeout, capture_output=True, encoding="utf-8"
            )
            text = (result.stdout or "") + "\n" + (result.stderr or "")
        else:
            log.parent.mkdir(parents=True, exist_ok=True)
            mode = "wb" if attempt == 0 else "ab"
            with log.open(mode) as handle:
                if attempt:
                    handle.write(f"\n--- GPU retry after {delay}s ---\n".encode("utf-8"))
                result = subprocess.run(
                    command, cwd=cwd, env=env, timeout=timeout, stdout=handle, stderr=subprocess.STDOUT
                )
            text = log.read_text(encoding="utf-8", errors="replace") if result.returncode else ""
        last = result
        if result.returncode == 0:
            return result
        if not gpu or not gpu_busy(text) or attempt == len(delays) - 1:
            if check:
                raise subprocess.CalledProcessError(result.returncode, command, output=text)
            return result
    return last

def vault_po(vault, iri):
    query = f"SELECT ?p ?o WHERE {{ <{iri}> ?p ?o }}"
    raw = native(HERE, ["sparql", "--vault", vault, "--query", query, "--format", "json", "--limit", "24"])
    facts = json.loads(raw.stdout)
    bindings = facts.get("bindings", [])
    labels = []
    for row in bindings:
        pred = str(row.get("?p", ""))
        obj = str(row.get("?o", "")).removesuffix("@en")
        if (
            pred.endswith("#label")
            or pred.endswith("/label")
            or pred.endswith("preferred_name")
            or pred.endswith("synonym")
            or pred.endswith("hasExactSynonym")
        ):
            labels.append(obj)
    return {
        "vault": pin(vault),
        "iri": iri,
        "predicateObjectKeys": ["?p", "?o"],
        "returned": facts.get("returned", len(bindings)),
        "labels": labels,
        "sample": bindings[:6],
    }

def read_label(vault, iri, label):
    query = ("SELECT ?p ?label WHERE { "
             f"<{iri}> ?p ?label }}")
    result = native(HERE,["sparql","--vault",vault,"--query",query,"--format","json","--limit",180])
    bindings = json.loads(result.stdout).get("bindings",[])
    labels = [str(row["?label"]).removesuffix("@en") for row in bindings
              if str(row.get("?p","")).endswith(("#label","preferred_name","hasExactSynonym"))]
    if label.casefold() not in {x.casefold() for x in labels}:
        raise ValueError(f"Missing {label} at {iri}: {labels}")
    return {"vault":pin(vault),"iri":iri,"requiredLabel":label,"returnedLabels":labels}

def confirm_identity():
    refs = [read_label(vault,iri,label) for key,fma,fl,uberon,ul in REFERENCES
            for vault,iri,label in (
                (VAULT_FMA,f"http://purl.org/sig/ont/fma/fma{fma}",fl),
                (VAULT_UBERON,f"http://purl.obolibrary.org/obo/UBERON_{uberon}",ul),
            )]
    return refs + [read_label(VAULT_UBERON,f"http://purl.obolibrary.org/obo/UBERON_{code}",label) for _,code,label in ADDITIONAL_UBERON]

def rdf_header():
    return HEADER + f"""@prefix a: <{NS}> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix fma: <http://purl.org/sig/ont/fma/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
"""

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
def overlay_n3():
    def iri(fragment):
        return f"<{ASSET_IRI}#{fragment}>"
    rows = [
        rdf_header(),
        f'<{ASSET_IRI}> a a:FetalShuntReference ; a:atlasJob "{JOB}" ; a:gestationalMinWeek 20 ; a:gestationalMaxWeek 36 ; '
        'a:ageBasis "obstetric gestational weeks" ; a:referenceScope "single schematic GA27 teaching pose within the GA20 to GA36 evidence window" ; '
        f'a:wallSurface <{WALL}> ; a:lumenCavity '+", ".join(f"<{name}>" for name in CAVITIES)+" ; "
        f'dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .',
        f'<{WALL}> a a:FetalCardiovascularHepaticTissue ; a:partOf <{ASSET_IRI}> .',
        f'{iri("fetal-cardiovascular-root")} a a:ReferenceFrame ; a:axes "left, cranial, anterior" ; a:unit "m" .',
    ]
    for k, (first,last) in enumerate((("right-atrium","left-atrium"),("pulmonary-trunk","descending-aorta"),("umbilical-vein","terminal-ivc"))):
        rows.append(f'<{CAVITIES[k]}> a a:FetalConduit ; a:partOf <{ASSET_IRI}> ; a:fromLandmark {iri(first)} ; a:toLandmark {iri(last)} ; '
                    f'a:memberKey "outputs/{NAMED_CAVITY_FRAGMENTS[k][1:]}.10d" .')
    for key,fma,_,uberon,_ in REFERENCES:
        rows.append(f'{iri(key)} a:fmaClass <http://purl.org/sig/ont/fma/fma{fma}> ; '
                    f'a:uberonClass <http://purl.obolibrary.org/obo/UBERON_{uberon}> .')
    for key,uberon,_ in ADDITIONAL_UBERON:
        rows.append(f'{iri(key)} a:uberonClass <http://purl.obolibrary.org/obo/UBERON_{uberon}> .')
    for part,parent,tether in (("heart","thoracic-reference-space","pericardial-attachment"),("liver","abdominal-reference-space","falciform-region")):
        rows.append(f'{iri(part)} a:partOf <{WALL}> ; a:parentCavityId {iri(parent)} ; a:suspendedById {iri(tether)} .')
    for start,stop in (
        ("right-atrium","foramen-ovale"),("foramen-ovale","left-atrium"),
        ("pulmonary-trunk","left-pulmonary-origin"),("left-pulmonary-origin","ductus-arteriosus"),
        ("ductus-arteriosus","aortic-isthmus"),("aortic-isthmus","descending-aorta"),
        ("umbilical-vein","portal-sinus"),("portal-sinus","ductus-venosus"),
        ("portal-sinus","hepatic-portal-extension"),("ductus-venosus","terminal-ivc"),
    ):
        rows.append(f'{iri(start)} a:referenceRouteTo {iri(stop)} .')
    rows.append(f'{iri("septum-primum")} a:partOf {iri("atrial-septum")} ; a:formsReliefOf {iri("foramen-ovale")} ; a:modeledIn "{SLUG}.10d" .')
    rows.append(f'{iri("foramen-ovale")} fma:contained_in {iri("heart")} .')
    rows.append(f'{iri("ductus-venosus")} fma:contained_in {iri("liver")} .')
    for name,plane,index,label in PLANES:
        key = f"section-{name}"
        roster = ROSTER[index]
        angle = SECTION_ANGLES[index]
        reason = SECTION_REASONS[index]
        rows.append(f'{iri(key)} a a:NamedSection ; a:partOf <{ASSET_IRI}> ; a:sectionKey "{name}" ; '
                    f'a:rosterSection "{roster}" ; a:displayLabel "{label}" ; a:plane "{",".join(map(fmt,plane))}" ; '
                    f'a:offsetM "{fmt(plane[3])}" ; a:planeAngleDegrees {angle} ; a:planeReason "{reason}" ; '
                    f'a:sectionLumen <{CAVITIES[index]}> ; a:memberKey "outputs/sections/{name}.json" .')
    for name,plane,companion in EXACT_CONTROLS:
        rows.append(f'{iri("section-"+name)} a a:MorphologyControl ; a:partOf <{ASSET_IRI}> ; '
                    f'a:controlPlane "{",".join(map(fmt,plane))}" ; '
                    f'a:companionSection {iri("section-"+companion)} ; a:memberKey "outputs/controls/{name}.10d" .')
    for week in (20,36):
        rows.append(
            f'<{ASSET_IRI}#ga{week}-fo-aperture-teaching-cast> a a:FetalApertureTeachingCast ; a:gestationalWeek {week} ; '
            f'a:referenceRegressionMm2 "{fo_regression_area(week):.2f}" ; a:scope "Atrial cast and septal aperture ratio only" ; '
            f'a:memberKey "outputs/stages/ga{week}-fo-aperture-teaching-cast.10d" ; dct:source <{SOURCES[2][0]}> .'
        )
    for url,year,description in SOURCES:
        rows.append(f'<{ASSET_IRI}> dct:source <{url}> . <{url}> dct:date "{year}" ; dct:description "{description}" .')
    return "\n".join(rows)+"\n"

def overlay_shacl():
    return rdf_header()+'''@prefix sh: <http://www.w3.org/ns/shacl#> .
a:FetalShuntReferenceShape a sh:NodeShape ; sh:targetClass a:FetalShuntReference ;
    sh:property a:FirstReferenceWeekProperty, a:LastReferenceWeekProperty, a:ThreeConduitsProperty .
a:FirstReferenceWeekProperty a sh:PropertyShape ; sh:path a:gestationalMinWeek ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:Literal .
a:LastReferenceWeekProperty a sh:PropertyShape ; sh:path a:gestationalMaxWeek ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:Literal .
a:ThreeConduitsProperty a sh:PropertyShape ; sh:path a:lumenCavity ; sh:minCount 3 ; sh:maxCount 3 ; sh:nodeKind sh:IRI .
a:NamedSectionShape a sh:NodeShape ; sh:targetClass a:NamedSection ; sh:property a:SelectedLumenProperty .
a:SelectedLumenProperty a sh:PropertyShape ; sh:path a:sectionLumen ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
a:ConduitShape a sh:NodeShape ; sh:targetClass a:FetalConduit ; sh:property a:FromLandmarkProperty, a:ToLandmarkProperty .
a:FromLandmarkProperty a sh:PropertyShape ; sh:path a:fromLandmark ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
a:ToLandmarkProperty a sh:PropertyShape ; sh:path a:toLandmark ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
'''

def overlay_shex():
    return HEADER+f'''PREFIX a: <{NS}>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
<FetalReference> {{
    a:gestationalMinWeek xsd:integer ;
    a:gestationalMaxWeek xsd:integer ;
    a:lumenCavity @<FetalConduit> {{3}}
}}
<FetalConduit> {{ a:fromLandmark IRI ; a:toLandmark IRI }}
<Section> {{ a:sectionKey xsd:string ; a:sectionLumen @<FetalConduit> }}
'''

def overlay_rules():
    return rdf_header()+'''{ ?part a:partOf ?parent . ?parent a:partOf ?ancestor . }
=> { ?part a:partOf ?ancestor . } .
{ ?start a:referenceRouteTo ?middle . ?middle a:referenceRouteTo ?end . }
=> { ?start a:referenceRouteToward ?end . } .
{ ?start a:referenceRouteTo ?middle . ?middle a:referenceRouteToward ?end . }
=> { ?start a:referenceRouteToward ?end . } .
'''

def overlay_authorship():
    return rdf_header()+f'<{ASSET_IRI}> dct:creator "Timothy Charles Holborn" ; dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .\n'

def overlay_manifest():
    sections = []
    for name,plane,index,label in PLANES:
        sections.extend([f"  - key: {name}",f"    rosterSection: {ROSTER[index]}",f"    displayLabel: {label}",
                         f"    plane: [{','.join(map(fmt,plane))}]",f"    offsetM: {fmt(plane[3])}",
                         f"    angleDegrees: {SECTION_ANGLES[index]}",f"    reason: {SECTION_REASONS[index]}",
                         f'    cavity: "{CAVITIES[index]}"'])
    controls = "\n".join(f"  - key: {name}\n    plane: [{','.join(map(fmt,plane))}]\n    companion: {companion}"
                         for name,plane,companion in EXACT_CONTROLS)
    return HEADER+f"""schema: yaml-ld-q42/v2
assetId: "{ASSET_IRI}"
asset_id: "{ASSET_IRI}"
jobId: {JOB}
type: FetalShuntReference
status: engineering-candidate
qualityProfile: production16
frame:
  unit: metre
  axes: [fetal left, cranial, anterior]
ageBasis: obstetric gestational weeks
gestationalReferenceWindow: [20, 36]
referenceScope: Single illustrative GA27 topology within the evidence window
referencePoseWeek: 27
otherWholeAnatomyWeeksRepresented: []
standaloneForamenOvaleApertureCastWeeks: [20, 36]
asset:
  geometry: {SLUG}.10d
  field: {SLUG}.sdfb
  semantics: semantics/element.q42
hmc:
  geometry: outputs/{SLUG}.10d
  field: outputs/{SLUG}.sdfb
  semanticVault: outputs/semantics/{SLUG}.q42
  sections: outputs/sections
sections:
{chr(10).join(sections)}
cardinalMorphologyControls:
{controls}
strata:
  L0: Signed interfaces between tissue and chamber or vessel lumen
  L1: SKL2 static landmarks and cavity children
  L2: Hemodynamics and tissue deformation outside geometric scope
  L3: Molecular kinetics outside geometric scope
  L4: Fetal atrial septal relief and vascular topology
  L5: Registered thoracoabdominal teaching regions
  L6: L6QuantumPhysics
  L6QuantumPhysics: Outside geometric scope
rights:
  copyright: {RIGHTS}
  license: {LICENSE}
  licenseIri: {LICENSE_IRI}
"""

def overlay_species():
    sources = "\n".join(f"- {year}. {description} <{url}>" for url,year,description in SOURCES)
    return HEADER+f"""
# Human fetal shunts, GA20 to GA36 reference scope

The original lofts depict a single illustrative fetal configuration for the
GA20 to GA36 obstetric evidence window. The native primary shows nominal GA27. The full anatomy at weeks 20 to 26 and 28 to 36 is outside the geometry scope. Separate GA20 and GA36 native atrial cast overlays vary only the modeled
septal aperture. Their area ratios use the published fetal FO-area regression
for those gestational weeks relative to week 27. The atlas plane and study
maximum-opening measurement are different sampling definitions. These overlays
demonstrate aperture scale alone. Anatomical growth of the heart, ductal arch
and venous pathways stays outside their scope.

Dimensions and static valve relief are modeled teaching values. The literature supports the reference routes and
developmental scope. No donor, serial growth, diagnostic dimensions, simulated
blood flow or valve timing is assigned to the pose.

The atrial cast joins right and left chambers through a narrowed interatrial
opening with asymmetrical septum primum relief on the left atrial side. The
ventricular casts provide location and septal context in a four-chamber
dissection. Physiological atrioventricular valve continuity lies outside the crop.

The left-sided great-vessel ROI follows the pulmonary trunk through the
left-pulmonary origin toward the ductal arch and descending aorta. The aortic
isthmus and LPA side branches are short native connected stubs. Ventricular
outflow beyond the cropped pulmonary inlet remains outside scope.

The intrahepatic venous cast joins umbilical inflow, portal sinus, narrow ductus
venosus, and the terminal caval vestibule. A connected hepatic portal branch
diverges at the portal sinus. The crop stops at the vestibule and hepatic
portal segment. Capped terminal sampling faces are geometry boundaries of
these finite reference regions.

## Evidence

{sources}
"""


def sparql_read(folder,vault,query):
    native_result = native(folder,["sparql","--vault",vault,"--query",query,"--format","json","--limit",1000])
    result = json.loads(native_result.stdout)
    return result.get("bindings",[])

def prepare_overlay(ontology):
    folder = package_dir()
    docs = {
        "source.vibe":overlay_vibe()[0],
        "element.n3":overlay_n3(),"element.shacl.ttl":overlay_shacl(),"element.shex":overlay_shex(),
        "partonomy-rules.n3":overlay_rules(),"authorship.n3":overlay_authorship(),
        "rights/authorship.n3":overlay_authorship(),"manifest.q42.yaml":overlay_manifest(),
        "species.md":overlay_species(),
    }
    for name,doc in docs.items():
        write_text(folder/name,doc)
    write_json(folder/"source-register.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "synth":pin(SYNTH),"ontologyReadback":ontology,
        "evidence":[{"url":url,"year":year} for url,year,_ in SOURCES],
    })
    p,f,l = f"<{NS}sectionKey>",f"<{NS}sectionLumen>",f"<{NS}plane>"
    query = f"SELECT ?section ?name ?lumen ?plane WHERE {{ ?section {p} ?name . ?section {f} ?lumen . ?section {l} ?plane . }}"
    window_query = f"SELECT ?first ?last WHERE {{ <{ASSET_IRI}> <{NS}gestationalMinWeek> ?first . <{ASSET_IRI}> <{NS}gestationalMaxWeek> ?last . }}"
    vaults = []
    triple_query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o }"
    for base in ("element",SLUG):
        vault = folder/f"{base}.q42"
        if not vault.exists():
            native(folder,["compile","--source",folder/"element.n3","--out",vault,"--format","n3"],
                   folder/f"{base}-compile.log")
        sections = sparql_read(folder,vault,query)
        window = sparql_read(folder,vault,window_query)
        assert len(window)==1 and str(window[0]["?first"]).split("^^",1)[0].strip('"')=="20" and str(window[0]["?last"]).split("^^",1)[0].strip('"')=="36", window
        assert sorted((row["?name"],row["?lumen"].strip("<>")) for row in sections) == sorted(
            (name,CAVITIES[cavity]) for name,_,cavity,_ in PLANES), sections
        vaults.append({"vault":pin(vault),"sections":sections,"gestationalWindow":window,
                       "tripleReadback":sparql_read(folder,vault,triple_query)})
    graphs = [sorted(json.dumps(row,sort_keys=True) for row in v["tripleReadback"]) for v in vaults]
    assert graphs[0] == graphs[1], (len(graphs[0]),len(graphs[1]))
    write_json(folder/"semantic-parity.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "parity":True,"tripleCount":len(graphs[0]),"byteEqual":sha(folder/"element.q42")==sha(folder/f"{SLUG}.q42"),
        "namedSectionQuery":query,"gestationalWindowQuery":window_query,"graphs":vaults,
    })

def split_pass(index):
    folder = package_dir()/"section-sources"/NAMED_CAVITY_FRAGMENTS[index][1:]
    vibe,entries = overlay_vibe(index)
    export = run_native_source(folder,vibe)
    return [(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries]

def geometry_pass():
    folder = package_dir()/"geometry"
    vibe,entries = overlay_vibe()
    export = run_native_source(folder,vibe)
    return [(f"retained/geometry/{key}","10d",key,export/key) for key in entries if key!="anatomy.10d"]


def produce_overlay():
    folder = package_dir()
    hmc = folder/f"{SLUG}.hmc"
    export = folder/"export"
    leaf,field = export/f"{SLUG}.10d",export/f"{SLUG}.sdfb"
    if hmc.is_file():
        return identity_from_10d(leaf),leaf,field,hmc
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(split_pass,i) for i in range(3)]
        jobs.append(pool.submit(geometry_pass))
        retained = [row for job in jobs for row in job.result()]
    bindings = [(filename,kind,key,folder/filename) for filename,kind,key in OVERLAY_INPUTS]
    bindings += retained
    for i,fragment in enumerate(NAMED_CAVITY_FRAGMENTS):
        source = folder/"section-sources"/fragment[1:]/"source.vibe"
        bindings.append((f"section-source-{i}.vibe","vibe",f"authoring/section-source-{i}.vibe",source))
    rows = [f'{{key: "{key}", kind: "{kind}", input: "{input_key}"}}' for input_key,kind,key,_ in bindings]
    pack = folder/"repack.vibe"
    write_text(pack,HEADER.replace("# ","// ")+"let mut asset = {files: [\n"+",\n".join(rows)+"\n]};\n")
    preflight(pack.read_text(encoding="utf-8"))
    args = ["produce","--profile","files","--quality-profile","production16",
            "--source",pack,"--out",hmc,"--export-dir",export,"--present",folder/f"{SLUG}.html"]
    for key, kind, source in dict.fromkeys((key,kind,source) for key,kind,_,source in bindings):
        args += ["--input",key,kind,source]
    native(folder,args,folder/"repack.log")
    return identity_from_10d(leaf),leaf,field,hmc



def read_cbor(stream):
    # QBDL v1 writes a definite-length CBOR footer.
    def take(count):
        data = stream.read(count)
        if len(data) != count:
            raise ValueError("Truncated CBOR footer")
        return data

    header = take(1)[0]
    kind, extra = divmod(header, 32)
    if extra >= 28:
        raise ValueError("Unsupported CBOR header")
    value = extra if extra < 24 else int.from_bytes(take(1 << (extra - 24)), "big")
    if kind == 0:
        return value
    if kind == 1:
        return -1 - value
    if kind == 2:
        return take(value)
    if kind == 3:
        return take(value).decode("utf-8")
    if kind == 4:
        return [read_cbor(stream) for _ in range(value)]
    if kind == 5:
        return {read_cbor(stream): read_cbor(stream) for _ in range(value)}
    if kind == 7 and extra in (20, 21, 22):
        return {20: False, 21: True, 22: None}[extra]
    raise ValueError("Unsupported CBOR type in package index")

def verify_hmc_members(bundle, export, names):
    """Verify native bundle contents against their indexed and exported bytes."""
    verified = {}
    with bundle.open("rb") as stream:
        header = stream.read(64)
        version, flags, count, start, size, total = unpack_from("<HHIQQQ", header, 4)
        if header[:4] != b"QBDL" or version != 1 or total != bundle.stat().st_size or start+size != total:
            raise RuntimeError(f"Invalid QBDL bundle structure: {bundle}")
        stream.seek(start)
        index = io.BytesIO(stream.read(size))
        rows = read_cbor(index)
        entries = {row["key"]:row for row in rows}
        if count != len(entries) or index.tell() != size:
            raise RuntimeError(f"Invalid QBDL member index: {bundle}")
        for name in names:
            key = "outputs/" + name
            row = entries[key]
            offset,length = row["offset"],row["length"]
            if offset < 64 or offset%(4096 if flags & 1 else 64) or offset+length > start:
                raise RuntimeError(f"Invalid QBDL member extent: {key}")
            stream.seek(offset)
            data = stream.read(length)
            digest = sha256(data).hexdigest()
            if digest != bytes(row["sha256"]).hex() or digest != sha(export/name):
                raise RuntimeError(f"QBDL member digest mismatch: {key}")
            verified[key] = digest
    return verified


def mesh_sections(path):
    """Read canonical quantized vertices and the native index buffer."""
    data = path.read_bytes()
    table, count = unpack_from("<II",data,56)
    start, length = next(
        unpack_from("<II", data, table+24*i+4) for i in range(count)
        if data[table+24*i] == 1
    )
    mesh = data[start:start+length]
    flags, verts, tris = unpack_from("<H2xII",mesh,0)
    positions = [unpack_from("<3H",mesh,40+6*i) for i in range(verts)]
    face_format = "<3H" if flags & 1 else "<3I"
    width = 6 if flags & 1 else 12
    faces = [unpack_from(face_format,mesh,40+6*verts+width*j) for j in range(tris)]
    mins = unpack_from("<3f",mesh,12)
    maxs = unpack_from("<3f",mesh,24)
    return positions, faces, mins, maxs

def reopen_overlay():
    heartbeat()
    folder = package_dir()
    hmc = folder / f"{SLUG}.hmc"
    strict = folder / "strict" / f"{SLUG}.hmc"
    export = folder / "strict" / "export"
    present = folder / "strict" / f"{SLUG}.html"
    strict.parent.mkdir(exist_ok=True)
    if not strict.exists():
        if export.exists() or present.exists():
            raise SystemExit(f"create-only refuse {strict} or {export} or {present}")
        native(
            folder,
            ["produce", "--reopen", hmc, "--out", strict, "--export-dir", export, "--present", present],
            folder / f"{RUN}-reopen.log",
            timeout=1800,
            gpu=True,
        )
    return sha(hmc) == sha(strict), strict

def preview_overlay():
    heartbeat()
    folder = package_dir()
    out = folder / "preview"
    leaf = folder / "export" / f"{SLUG}.10d"
    if out.exists():
        return out
    native(
        folder,
        [
            "preview",
            "--asset",
            leaf,
            "--out",
            out,
            "--hmc",
            folder / f"{SLUG}.hmc",
            "--asset-key",
            f"outputs/{SLUG}.10d",
        ],
        folder / f"{RUN}-preview.log",
        timeout=900,
        gpu=True,
    )
    return out

def verify_overlay():
    folder = package_dir()
    log = folder / f"{RUN}-verify.log"
    native(folder, ["verify-outputs", folder / "export"], log, timeout=180)
    result=json.loads(log.read_text(encoding="utf-8"))
    assert result.get("overall_technical_status")=="pass", result
    return log

def validate_overlay(leaf):
    run=package_dir()
    model_inputs = {
        "height_or_length_m": (sum(abs(v) for v in [mesh_sections(leaf)[2][1],mesh_sections(leaf)[3][1]]), "Derived"),
        "body_mass_kg": ("No body mass claim", "ModelAssumption"),
        "cortical_bmd_g_cm3": ("Cortical mineral density is outside the model", "ModelAssumption"),
        "kinematic_solver_regime": ("SKL2 static fetal shunt landmark registration", "ModelAssumption"),
        "joint_swing_twist_limits": ([0,0,0,0], "ModelAssumption"),
        "musculotendon_actuation_pathways": ("Unmeasured excitation and contraction timing", "ModelAssumption"),
        "multiscale_strata_l0_l6": (["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"], "Derived"),
    }
    payload = {
        "subject_class":"HumanAnatomy",
        "asset_10d_path":str(run/"export"/f"{SLUG}.10d"),
        "fields":[{"name":name,"value":value,"claim_basis":basis}
                  for name,(value,basis) in model_inputs.items()],
        "data_ttl":(run/"element.n3").read_text(encoding="utf-8"),
        "shapes_ttl":(run/"element.shacl.ttl").read_text(encoding="utf-8"),
    }
    write_json(run/"parameter-ledger.json",{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,"subjectClass":"HumanAnatomy","fields":payload["fields"],"measuredGeometry":identity_from_10d(leaf),"unknowns":["Whole-fetus mass", "Live mechanical parameters", "Physiological flow magnitudes"]})
    requests = [
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "protocolVersion":"2025-03-26","capabilities":{},
            "clientInfo":{"name":"wave65-fetal-shunts-author","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{
            "name":"synth_validate_model","arguments":payload}},
    ]
    if sha(SYNTH) != SYNTH_SHA:
        raise RuntimeError("Pinned Synth executable digest changed")
    env = dict(os.environ, SYNTH_INPUT_ROOT=r"C:\github", SYNTH_OUTPUT_ROOT=str(HERE))
    result = subprocess.run([str(SYNTH),"mcp"],cwd=HERE,env=env,
                            input="\n".join(map(json.dumps,requests))+"\n",
                            capture_output=True,encoding="utf-8",timeout=180)
    (run/"validate.log").write_text(result.stdout+"\n"+result.stderr,encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Pinned Synth validation failed, see {run/'validate.log'}")
    messages = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    response = next(message for message in messages if message.get("id") == 2)
    if response.get("error") or response["result"].get("isError"):
        raise RuntimeError(f"Pinned Synth model validation error: {response}")
    content = response["result"].get("structuredContent")
    if content is None:
        content = json.loads(response["result"]["content"][0]["text"])
    if content.get("status") != "pass":
        raise RuntimeError(f"Pinned Synth model validation did not pass, see {run/'validate.log'}")
    return content

def cut_contours(surface, plane):
    """Measure closed cavity contours in the native triangle surface."""
    pivot = max(range(3), key=lambda axis: abs(plane[axis]))
    axes = [axis for axis in range(3) if axis != pivot]
    graph = defaultdict(set)
    for triangle in surface:
        values = [sum(p[i]*plane[i] for i in range(3)) + plane[3] for p in triangle]
        hits = set()
        for i in range(3):
            j = (i + 1) % 3
            if (values[i] < 0) == (values[j] < 0):
                continue
            t = values[i] / (values[i] - values[j])
            hits.add(tuple(round((triangle[i][axis] + t*(triangle[j][axis] - triangle[i][axis])) * 1e8)
                           for axis in axes))
        if len(hits) == 2:
            first, second = hits
            graph[first].add(second)
            graph[second].add(first)
    remaining = set(graph)
    loops = []
    open_vertices = sum(len(neighbors) != 2 for neighbors in graph.values())
    while remaining:
        first = min(remaining)
        stack, component = [first], {first}
        while stack:
            point = stack.pop()
            unseen = graph[point] - component
            component.update(unseen)
            stack.extend(unseen)
        remaining.difference_update(component)
        if len(component) < 3 or any(len(graph[point]) != 2 for point in component):
            continue
        points, visited = [first], {first}
        previous, point = first, min(graph[first])
        while point not in visited:
            points.append(point)
            visited.add(point)
            following, = graph[point] - {previous}
            previous, point = point, following
        if point != first or visited != component:
            raise ValueError("Closed mesh section failed to trace a simple polygon")
        pairs = list(zip(points, points[1:] + points[:1]))
        moments = [(a[0]*b[1]-a[1]*b[0], a, b) for a, b in pairs]
        twice_area = sum(c for c, _, _ in moments)
        if abs(twice_area) < 1:
            continue
        xyz = [0.0, 0.0, 0.0]
        for k, axis in enumerate(axes):
            xyz[axis] = sum(c*(a[k]+b[k]) for c, a, b in moments) * 1e-8 / (3*twice_area)
        xyz[pivot] = -(plane[3] + sum(plane[axis]*xyz[axis] for axis in axes)) / plane[pivot]
        area = abs(twice_area) * 0.5 * 1e-10 / abs(plane[pivot])
        loops.append((points, {"centroidM": xyz, "areaMm2": area}))

    def contains(polygon, point):
        x, y = point
        inside = False
        for p, q in zip(polygon, polygon[1:] + polygon[:1]):
            if (p[1] > y) != (q[1] > y):
                inside ^= x < p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])
        return inside

    cavities = [meta for polygon, meta in loops
                if sum(contains(outer, polygon[0]) for outer, other in loops
                       if other["areaMm2"] > meta["areaMm2"]) % 2]
    return {"openVertices": open_vertices, "wallAndCavityContourCount": len(loops),
            "contours": [meta for _,meta in loops], "cavities": cavities}
def q_hash(iri):
    value=0xcbf29ce484222325
    for byte in iri.encode("utf-8"):
        value=((value ^ byte)*0x100000001b3) & 0xffffffffffffffff
    return value & 0x0fffffffffffffff


def rig_children(leaf):
    rig=section_bytes(leaf,0x10)
    assert rig[:4]==b"SKL2"
    version,_,count=unpack_from("<HHH",rig,4)
    assert version==2 and len(rig)>=32+64*count
    entries=dict(unpack_from("<QH",rig,32+64*i) for i in range(count))
    root_id=unpack_from("<Q",rig,32)[0]
    assert root_id==q_hash(ASSET_IRI+"#fetal-cardiovascular-root") and entries[root_id]==65535
    return {iri:entries.get(q_hash(iri))==0 for iri in CAVITIES}


def cavity_iri_gate(leaf, run):
    folder = package_dir()
    string_bytes = section_bytes(leaf,8)
    assert string_bytes.startswith(b"CBLD"), "Missing canonical semantic string table"
    iri_hits = {iri:iri.encode("utf-8") in string_bytes for iri in CAVITIES}
    sections = []
    for name,plane,index,label in PLANES:
        path = folder/"export"/"sections"/f"{name}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        source = folder/"export"/f"{NAMED_CAVITY_FRAGMENTS[index][1:]}.10d"
        wall_count = doc.get("cut_wall_triangles",0)
        lumen_count = doc.get("lumen_triangles",0)
        picks = [group for group in doc["pick_groups"] if group["surface_region"] == 2]
        sections.append({
            "key":name,"path":path.as_posix(),"displayLabel":label,"plane_abcd":doc["plane_abcd"],
            "offsetM":plane[3],"angleDegrees":SECTION_ANGLES[index],"reason":SECTION_REASONS[index],"rosterSection":ROSTER[index],
            "expectedLumenIri":CAVITIES[index],"source":pin(source),"sourceShaBound":doc["source_sha256"] == sha(source),
            "wall_triangles":wall_count,"lumen_triangles":lumen_count,"lumenPicks":picks,
            "pass":wall_count>=200 and lumen_count>=350 and len(picks)==1
                   and picks[0]["iri"]==CAVITIES[index] and doc["source_sha256"]==sha(source)
                   and all(abs(x-y)<1e-8 for x,y in zip(plane,doc["plane_abcd"])),
        })
    children=rig_children(leaf)
    return {"primary10dFullIris":iri_hits,"primarySkl2Children":children,"sections":sections,
            "pass":all(iri_hits.values()) and all(children.values()) and all(s["pass"] for s in sections)}

def mesh_surface(path):
    quantized,faces,lo,hi = mesh_sections(path)
    points = [tuple(a+(b-a)*q/65535 for q,a,b in zip(p,lo,hi)) for p in quantized]
    return [tuple(points[i] for i in tri) for tri in faces]

def topology_probe(path):
    vertices,faces,lo,hi = mesh_sections(path)
    counts = Counter()
    signs = Counter()
    adjacent = defaultdict(set)
    degenerate = 0
    for f in faces:
        triangle = [vertices[i] for i in f]
        if len(set(triangle))<3:
            degenerate += 1
            continue
        for a,b in zip(triangle,triangle[1:]+triangle[:1]):
            edge = tuple(sorted((a,b)))
            counts[edge] += 1
            signs[edge] += 1 if a<b else -1
            adjacent[a].add(b)
            adjacent[b].add(a)
    unseen = set(adjacent)
    components = []
    lookup = {}
    while unseen:
        root = unseen.pop()
        stack = [root]
        component = [root]
        index = len(components)
        lookup[root] = index
        while stack:
            point=stack.pop()
            fresh = adjacent[point]&unseen
            stack.extend(fresh)
            component.extend(fresh)
            lookup.update((p,index) for p in fresh)
            unseen.difference_update(fresh)
        bounds = [[lo[a]+(hi[a]-lo[a])*func(q[a] for q in component)/65535 for a in range(3)]
                  for func in (min,max)]
        components.append({"vertices":len(component),"boundsM":bounds,"signedVolumeMm3":0.0,
                           "openEdges":0,"nonmanifoldEdges":0,"windingDefects":0})
    for (a,b),count in counts.items():
        comp = components[lookup[a]]
        comp["openEdges"] += count==1
        comp["nonmanifoldEdges"] += count>2
        comp["windingDefects"] += signs[(a,b)]!=0
    for a,b,c in mesh_surface(path):
        q = tuple(round((v-u)*65535/(w-u)) for v,u,w in zip(a,lo,hi))
        cross = (b[1]*c[2]-b[2]*c[1], b[2]*c[0]-b[0]*c[2], b[0]*c[1]-b[1]*c[0])
        components[lookup[q]]["signedVolumeMm3"] += 1e9*sum(x*y for x,y in zip(a,cross))/6
    negative = sum(c["signedVolumeMm3"]<0 for c in components)
    strict = len(components)==8 and negative==3 and degenerate==0 and all(
        not(c["openEdges"] or c["nonmanifoldEdges"] or c["windingDefects"]) for c in components)
    return {"triangles":len(faces),"degenerateTriangles":degenerate,"components":components,
            "negativeComponents":negative,"pass":strict}

def field_probe(field):
    raw = field.read_bytes()
    version, encoding, count = unpack_from("<HBxI",raw,4)
    assert raw[:4]==b"SDFB" and version in (2,3) and encoding==1
    origin = unpack_from("<3f",raw,12)
    spacing = unpack_from("<3f",raw,24)
    scale = unpack_from("<f",raw,36)[0]
    size = tuple(8*n for n in unpack_from("<3I",raw,40))
    stride = (len(raw)-64)//count
    levels = defaultdict(dict)
    for i in range(count):
        start = 64+i*stride
        x,y,z,level = unpack_from("<IIIB",raw,start)
        for j,val in enumerate(unpack_from("<512h",raw,start+64)):
            occupied=bool(raw[start+1088+j//8] & (1 << (j%8)))
            value=val*scale if val else (-scale/4 if occupied else scale/4)
            levels[level][(x*8+j%8,y*8+j//8%8,z*8+j//64)] = value
    top = max(levels)
    factor = 2**top
    spacing = tuple(value/factor for value in spacing)
    size = tuple((count-1)*factor+1 for count in size)
    def distance(cell,level=top):
        if level==0:
            return levels[0].get(cell,32767*scale)
        exact = levels[level].get(cell)
        if exact is not None:
            return exact
        weights = [[(v//2,1)] if v%2==0 else [(v//2,.5),(v//2+1,.5)] for v in cell]
        return sum(wx*wy*wz*distance((x,y,z),level-1) for (x,wx),(y,wy),(z,wz) in product(*weights))
    def positive(cell):
        return distance(cell)>=0
    regions = {
        "foramenOvale": [(-10,7.9,1.1),(0,5.1,2.4),(11,7.8,-.1)],
        "ductusArteriosus": [(27,17,12.7),(27,22,12.8),(23.8,28,12.4),(25.6,33,9.8),
                           (26.5,37,4.6),(27,38,-2.2),(27,35.3,-8.7),(27,31.0,-12.8),
                           (31,23,-16.2),(31.3,19,-17.0),(34.9,28.8,12.5),(19.7,23.3,-15.2)],
        "ductusVenosus": [(11,-55,-9.7),(11,-49.2,-12.9),(11,-45.7,-15.6),
                          (11,-42.4,-17.8),(11,-38.8,-19.5),(11,-35.4,-22),
                          (11,-32.8,-22.6),(6.8,-42.4,-15.0)],
        "rightVentricle": [(-7.0,-12,.5),(-8.5,-7.5,.7)],
        "leftVentricle": [(10,-14,-.2),(10.1,-8.5,-.6)],
    }
    steps = tuple(tuple(sign * v for v in direction)
                  for direction in product((0,1),repeat=3) if any(direction) for sign in (-1,1))
    groups = {}
    voxel_sets = []
    for name,anchors in regions.items():
        cells = [tuple(round((p*.001-o)/d) for p,o,d in zip(anchor,origin,spacing)) for anchor in anchors]
        seed = cells[0]
        queue = deque([seed]) if positive(seed) else deque()
        visited = set(queue)
        exterior = False
        while queue:
            cell=queue.popleft()
            if any(v<=0 or v>=n-1 for v,n in zip(cell,size)):
                exterior=True
                break
            for step in steps:
                trial=tuple(a+b for a,b in zip(cell,step))
                if trial not in visited and positive(trial):
                    visited.add(trial)
                    queue.append(trial)
        checks = [{"pointMm":p,"cell":c,"signedDistanceM":distance(c),"connected":c in visited}
                  for p,c in zip(anchors,cells)]
        groups[name] = {"seed":seed,"samples":checks,"voxels":len(visited),"exteriorConnection":exterior,
                        "pass":not exterior and all(row["connected"] for row in checks)}
        voxel_sets.append(visited)
    separate = all(not a.intersection(b) for i,a in enumerate(voxel_sets) for b in voxel_sets[:i])
    barriers=[]
    for name,point in (("interventricular septum",(0,-12,0)),
                       ("right AV separator",(-8,-.5,0)),("left AV separator",(10,-.45,0))):
        cell=tuple(round((p*.001-o)/d) for p,o,d in zip(point,origin,spacing))
        sampled=distance(cell)
        barriers.append({"label":name,"pointMm":point,"cell":cell,"signedDistanceM":sampled,"tissue":sampled<0})
    return {"spacingM":spacing,"refinementLevel":top,"neighborCount":len(steps),"separateRegions":separate,
            "regions":groups,"barrierWitnesses":barriers,"pass":separate and all(row["pass"] for row in groups.values())}


def write_handoff(meta, leaf, field, hmc, match, strict, preview, verify_log, cuts, receipt, cavity_gate):
    folder = package_dir()
    paths = [Path(__file__), HERE/"shunts.py", HERE/"crossings.py", leaf,field,hmc,strict,
             folder/"semantic-parity.json",folder/"source-register.json",verify_log,receipt,
             folder/"parameter-ledger.json",folder/"validate.log"]
    paths.extend(folder/name for name,_,_ in OVERLAY_INPUTS)
    paths.extend(preview.glob("*-view-assumed.png"))
    for directory in ("geometry","section-sources","supplement-preview"):
        paths.extend(p for p in (folder/directory).rglob("*") if p.is_file() and p.suffix != ".lock")
    paths.extend(p for p in (folder/"export").rglob("*") if p.is_file())
    paths.extend((folder/"repack.vibe",folder/"repack.log"))
    observations = [
        "The native main asset represents a schematic GA27 anatomy crop in a GA20 through GA36 human evidence window. GA20 and GA36 standalone native casts show only the modeled reference aperture scaling.",
        "Three native source-bound lumen picks select the continuous interatrial throat, left-sided ductal arch and intrahepatic venous conduit. The native cuts use the same signed wall frame.",
        "The septum primum relief is integrated into the atrial septal wall. A thinner movable leaflet, realistic leaflet compliance and opening timing remain outside scope.",
        "Pulmonary trunk, left pulmonary, isthmic/descending and hepatic portal segments have connected native branches within the crop. The vessel ROI ends are capped at modeled boundaries. Ventricular connection to the great-vessel crop and caval connection to the right atrium are outside the model.",
        "No blood-flow rate or direction derives from static geometry. Reference route relations and Doppler citations are part of the N3.",
        "Modeled route isolation is audited on each conduitÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢s named native field. The shared physical wall mesh is byte-identical across leaves. The verification report also records coarse-grid behavior outside each fieldÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢s named conduit.",
    ]
    write_json(HERE/"producer-handoff.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "job":JOB,"assetId":ASSET_IRI,"producer":PRODUCER,"candidateRun":RUN,
        "memberKey":f"outputs/{SLUG}.10d","reopenMatch":match,
        "observations":observations,"identity":meta,"sections":cuts,"cavityIriGate":cavity_gate,
        "artifacts":[pin(p.resolve()) for p in dict.fromkeys(paths)],
    })


def geometry_checks(folder,leaf):
    geometry=topology_probe(leaf)
    quantized,faces,lo,hi=mesh_sections(leaf)
    points=[tuple(lo[i]+(hi[i]-lo[i])*z[i]/65535 for i in range(3)) for z in quantized]
    crossing=surface_pair_screen(points,faces)
    sections=[]
    full_surface=mesh_surface(leaf)
    for name,plane,index,label in PLANES:
        row=cut_contours(full_surface,plane)
        row.update({"key":name,"expectedCavityCount":1,"pass":row["openVertices"]==0 and len(row["cavities"])==1})
        sections.append(row)
    controls=[]
    for name,plane,companion in EXACT_CONTROLS:
        controls.append({"name":name,"plane":plane,"companion":companion,
                         "source":pin(folder/"export"/f"controls/{name}.10d"),
                         "fullMeshContours":cut_contours(full_surface,plane)})
    stages=[]
    for week in (20,36):
        stage=folder/"export"/f"stages/ga{week}-fo-aperture-teaching-cast.10d"
        stages.append({"week":week,"leaf":pin(stage),"regressionAreaMm2":fo_regression_area(week),
                       "nativeContour":cut_contours(mesh_surface(stage),(1,0,0,0))})
    return {"topology":geometry,"crossings":crossing,"sections":sections,"controls":controls,"apertureStageCasts":stages,
            "pass":geometry["pass"] and not crossing["crossingPairs"] and all(s["pass"] for s in sections)}


def main():
    folder = package_dir()
    prepare_overlay(confirm_identity())
    meta,leaf,field,hmc = produce_overlay()
    guard = cavity_iri_gate(leaf,RUN)
    match,strict = reopen_overlay()
    preview = preview_overlay()
    for name in ("controls/four-chamber-foramen-ovale",f"controls/{ROSTER[1]}",
                 "aortopulmonary-cast","umbilicocaval-cast","stages/ga20-fo-aperture-teaching-cast","stages/ga36-fo-aperture-teaching-cast"):
        source = folder/"export"/f"{name}.10d"
        target = folder/"supplement-preview"/name
        if not target.exists():
            native(folder,["preview","--asset",source,"--out",target],
                   target.with_name(f"{target.name}-preview.log"))
    verify_log = verify_overlay()
    validation = validate_overlay(leaf)
    sources = [folder/"export"/f"{fragment[1:]}.10d" for fragment in NAMED_CAVITY_FRAGMENTS]
    probe = folder/"geometry"/"export"/"anatomy.10d"
    mesh_hashes = [sha256(section_bytes(p,1)).hexdigest() for p in [leaf,*sources,probe]]
    geometry = geometry_checks(folder,leaf)
    fields = [field_probe(folder/"export"/f"{fragment[1:]}.sdfb") for fragment in NAMED_CAVITY_FRAGMENTS]
    designated=("foramenOvale","ductusArteriosus","ductusVenosus")
    for name,field_report in zip(designated,fields):
        field_report["designatedConduit"]=name
        field_report["designatedConduitPass"]=field_report["regions"][name]["pass"]
    package_members = [p.relative_to(folder/"export").as_posix() for p in (folder/"export").rglob("*")
                       if p.is_file()]
    contents = verify_hmc_members(hmc,folder/"export",package_members)
    receipt=folder/"verification.json"
    write_json(receipt,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "identity":meta,"cavityIriGate":guard,"byteEqualInlineWallMesh":len(set(mesh_hashes))==1,
        "inlineMeshSha256":mesh_hashes,"geometry":geometry,
        "nativeSignedField":fields,
        "signedFieldScope":"Each named conduit is gated on its matching native field. Other effects of local refinement in the shared mesh remain reported separately.",
        "actualHmcMembers":contents,
        "fieldRecipes":[{"cavityIri":iri,"resolution":56 if i==0 else 48,"paddingM":FIELD_PADDINGS[i],
                         "bandVoxels":4,"refinementBoundsM":REFINEMENT_BOUNDS[i]} for i,iri in enumerate(CAVITIES)],
        "strictReopen":match,"nativeOutputVerify":pin(verify_log),"nativeModelValidate":validation,
    })
    assert match and guard["pass"] and len(set(mesh_hashes))==1, (match,guard,mesh_hashes)
    assert meta["mesh_triangle_count"]>=4500 and all(meta[k] for k in ("has_holo","has_sdfb","has_cbld","has_skl2")) and not meta["has_aref"]
    assert geometry["pass"],geometry
    assert all(field_report["regions"][name]["pass"] for name,field_report in zip(designated,fields)),fields
    if RUN=="canonical":
        write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,guard["sections"],receipt,guard)


def section_bytes(path, want):
    data = path.read_bytes()
    table,count = unpack_from("<II",data,56)
    for i in range(count):
        row = table+24*i
        if data[row]==want:
            pos,size=unpack_from("<II",data,row+4)
            return data[pos:pos+size]
    raise ValueError(f"Missing 10D section {want}")


if __name__ == "__main__":
    probe() if "--probe" in sys.argv else main()


