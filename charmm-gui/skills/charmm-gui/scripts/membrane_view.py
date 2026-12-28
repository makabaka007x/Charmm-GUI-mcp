"""Generate schematic and assembled-bilayer previews from checked lipid counts."""

from collections import Counter
from itertools import groupby
import math
from pathlib import Path, PurePosixPath
import re
import tarfile
from uuid import uuid4

from offline_preview import export

UPPER_COLOR = "#167D87"
LOWER_COLOR = "#CF6541"
STEROLS = {"CHL1", "CHOL"}
MAX_COORDINATE_BYTES = 32 * 1024 * 1024


def output_directory(path):
    directory = Path(path)
    if not directory.is_absolute() or not directory.is_dir():
        raise ValueError("Choose an existing absolute output directory.")
    return directory


def preview(output_dir, width_nm=4.0, headgroup_separation_nm=3.8):
    directory = output_directory(output_dir)
    if not all(math.isfinite(value) and 0 < value <= 100 for value in
               (width_nm, headgroup_separation_nm)):
        raise ValueError("Preview dimensions must be greater than zero and at most 100 nm.")
    grid = [width_nm * index / 8 for index in range(9)]
    stem = directory / f"membrane-plan-{uuid4().hex[:8]}"
    offline = export(stem, {
        "title": "Membrane plan",
        "details": f"{width_nm:g} nm lateral guide · {headgroup_separation_nm:g} nm reference separation",
        "note": "Schematic guide points. Actual lipid counts are available after building.",
        "labels": ["Upper leaflet guide", "Lower leaflet guide", "Lipid count pending"],
        "colors": [UPPER_COLOR, LOWER_COLOR],
        "box": [width_nm, width_nm, headgroup_separation_nm],
        "schematic": True,
        "points": [[leaflet, x, y, z, ""]
                   for leaflet, z in ((0, headgroup_separation_nm), (1, 0.0))
                   for x in grid for y in grid],
    })
    return {
        "previews": offline,
        "warning": "The grid points are schematic markers. Lipid counts become available after the build.",
    }


def input_texts(source):
    if source.is_dir():
        folder = source if (source / "step5_input.gro").is_file() else source / "gromacs"
        coordinates = folder / "step5_input.gro"
        topology = folder / "topol.top"
        sizing = folder.parent / "step3_size.str"
        for file in (coordinates, topology):
            if not file.is_file() or file.stat().st_size > MAX_COORDINATE_BYTES:
                raise ValueError(f"Missing or oversized GROMACS input: {file.name}.")
        return (coordinates.read_text(encoding="ascii"), topology.read_text(encoding="ascii"),
                sizing.read_text(encoding="ascii") if sizing.is_file() else "")
    if not source.is_file():
        raise ValueError("Choose a CHARMM-GUI archive or an extracted GROMACS input folder.")
    wanted = {("gromacs", "step5_input.gro"), ("gromacs", "topol.top"), ("step3_size.str",)}
    contents = {}
    try:
        with tarfile.open(source, "r:gz") as archive:
            for member in archive:
                parts = PurePosixPath(member.name).parts
                key = parts[-2:] if parts[-2:] in wanted else parts[-1:]
                if key not in wanted:
                    continue
                if key in contents or not member.isfile() or member.size > MAX_COORDINATE_BYTES:
                    raise ValueError(f"Unexpected archive member for {key[-1]}.")
                with archive.extractfile(member) as stream:
                    contents[key] = stream.read().decode("ascii")
    except (tarfile.TarError, EOFError) as error:
        raise ValueError("Cannot read the CHARMM-GUI archive.") from error
    required = wanted - {("step3_size.str",)}
    if not required <= contents.keys():
        raise ValueError("The archive does not contain both GROMACS coordinates and topology.")
    return (contents[("gromacs", "step5_input.gro")], contents[("gromacs", "topol.top")],
            contents.get(("step3_size.str",), ""))


def read_gro(coordinates):
    lines = coordinates.splitlines()
    if len(lines) < 3:
        raise ValueError("Incomplete GROMACS coordinate file.")
    atom_count = int(lines[1])
    if len(lines) != atom_count + 3:
        raise ValueError("Unexpected atom count in the GROMACS structure.")
    lengths = [float(value) for value in lines[-1].split()]
    if len(lengths) not in (3, 9) or any(abs(value) > 0.00001 for value in lengths[3:]):
        raise ValueError("Membrane visualization currently requires an orthorhombic box.")
    if not all(math.isfinite(value) and value > 0 for value in lengths[:3]):
        raise ValueError("Invalid GROMACS box dimensions.")
    records = []
    for line in lines[2:-1]:
        name = line[5:10].strip()
        atom = line[10:15].strip()
        decimals = [match.start() for match in re.finditer(r"\.", line[20:])]
        if len(decimals) < 3:
            raise ValueError("Unexpected coordinate format in the GROMACS structure.")
        width = decimals[1] - decimals[0]
        xyz = tuple(float(line[offset:offset + width]) for offset in range(20, 20 + 3 * width, width))
        records.append(((line[:5], name), (atom, xyz)))
    residues = [(key[1], [record[1] for record in group])
                for key, group in groupby(records, key=lambda record: record[0])]
    return residues, lengths[:3]


def molecule_counts(topology):
    molecules = Counter()
    section = None
    for row in topology.splitlines():
        row = row.split(";", 1)[0].strip()
        if row.startswith("["):
            section = row.strip("[] ").lower()
        elif section == "molecules" and row and not row.startswith("#"):
            fields = row.split()
            if len(fields) < 2:
                raise ValueError("Incomplete molecule entry in GROMACS topology.")
            name, count = fields[:2]
            molecules[name] += int(count)
    return molecules


def leaflet_assignment(residues, lipids, box, expected):
    groups = {"U": Counter(), "L": Counter()}
    points = []
    box_x, box_y, box_z = box
    z_values = {"U": [], "L": []}
    for index, (name, atoms) in enumerate(residues):
        if name not in lipids:
            continue
        marker_name = "O3" if name in STEROLS else "P"
        head = [xyz for atom, xyz in atoms if atom == marker_name]
        if len(head) != 1:
            raise ValueError(f"Expected one headgroup marker {marker_name} on each {name} residue.")
        x, y, z = head[0]
        z %= box_z
        chain = "U" if z > box_z / 2 else "L"
        groups[chain][name] += 1
        z_values[chain].append(z)
        points.append([0 if chain == "U" else 1, x % box_x, y % box_y, z,
                       f"{name} {index+1} ({marker_name})"])
    if any(not counts for counts in groups.values()) or min(z_values["U"]) - max(z_values["L"]) < 0.5:
        raise ValueError("The headgroups do not form two separated leaflets about the box center.")
    observed = groups["U"] + groups["L"]
    if any(observed[name] != expected[name] for name in lipids):
        raise ValueError("Coordinate-derived lipid counts disagree with the GROMACS topology.")
    return groups, points


def result(source_path, output_dir, lipid_names):
    directory = output_directory(output_dir)
    path = Path(source_path)
    if not path.is_absolute():
        raise ValueError("Choose an absolute path to the downloaded archive or GROMACS directory.")
    if not lipid_names or any(not re.fullmatch(r"[A-Za-z0-9_+-]+", name) for name in lipid_names):
        raise ValueError("Pass the CHARMM-GUI lipid names used in the submission.")
    lipids = set(lipid_names)
    coord, topology, sizing = input_texts(path)
    residues, lengths = read_gro(coord)
    groups, points = leaflet_assignment(residues, lipids, lengths, molecule_counts(topology))
    for chain, key in (("U", "NLIPTOP"), ("L", "NLIPBOT")):
        match = re.search(rf"(?im)^\s*SET\s+{key}\s*=\s*(\d+)", sizing)
        if match and int(match[1]) != sum(groups[chain].values()):
            raise ValueError(f"Coordinate-derived leaflet count disagrees with {key} in step3_size.str.")
    labels = []
    for chain, name in (("U", "Upper"), ("L", "Lower")):
        composition = " + ".join(f"{count} {lipid}" for lipid, count in sorted(groups[chain].items()))
        labels.append(f"{name} leaflet: {composition}")
    total = sum(sum(group.values()) for group in groups.values())
    labels.append(f"Total: {total} lipids")
    stem = directory / f"assembled-membrane-{uuid4().hex[:8]}"
    offline = export(stem, {
        "title": "Assembled lipid bilayer",
        "details": "Simulation box  " + " × ".join(f"{length:.2f}" for length in lengths) + " nm",
        "note": "One point per lipid (phospholipid P or sterol O3). Water, ions and tails are hidden.",
        "labels": labels,
        "colors": [UPPER_COLOR, LOWER_COLOR],
        "box": lengths,
        "schematic": False,
        "points": points,
    })
    return {
        "previews": offline,
        "counts": {"upper": dict(groups["U"]), "lower": dict(groups["L"]), "total": total},
        "box_nm": lengths,
        "sizing_record_checked": bool(sizing),
    }
