"""Produce a summary from the same verified counts used by the machine-readable manifest."""

from os.path import relpath

from apps.ml.settings import PARTITIONS, Settings


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def quality_markdown(
    settings: Settings,
    validation: dict,
    transformed: dict,
    duplicates: dict,
    split: dict,
    figures: list[dict],
) -> str:
    source = validation["source"]
    result = [
        "# Laporan kualitas dataset SmartCV AI",
        "",
        f"Dataset `{source['dataset_id']}` memakai lisensi **{source['license']}**.",
        f"Revisi sumber yang tercatat `{source['revision']}`.",
        f"[Kartu dataset]({source['repository_url']})",
        "",
        "## Integritas dan skema",
        "",
        "| Tabel | Baris | Kolom | ID unik | Null tingkat atas | Duplikat baris utuh | SHA-256 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for role, entry in validation["tables"].items():
        num_null = sum(item["null_count"] for item in entry["columns"])
        checksum = validation["files"][role]["copies"]["organized"]["sha256"]
        result.append(
            f"| {role} | {number(entry['rows'])} | {len(entry['columns'])} | "
            f"{number(entry['unique_ids'])} | {number(num_null)} | "
            f"{entry['duplicate_rows']} | `{checksum}` |"
        )
    verified_files = sum(len(row["copies"]) for row in validation["files"].values())
    result += [
        "",
        f"Hash diverifikasi untuk {verified_files} berkas "
        "(asli, incoming, dan raw terorganisasi). "
        f"Validasi menghasilkan {validation['errors']} error "
        f"dan {validation['warnings']} peringatan.",
        "",
    ]
    for role, entry in validation["tables"].items():
        result.extend(
            [
                f"### {role}",
                "",
                "| Kolom | Tipe Arrow | Null |",
                "| --- | --- | ---: |",
                *(
                    f"| `{column['name']}` | `{column['type']}` | {column['null_count']} |"
                    for column in entry["columns"]
                ),
                "",
            ]
        )
    result.extend(
        [
            "### Struktur list",
            "",
            "| Tabel dan kolom | Panjang minimum–maksimum | List null | List kosong "
            "| Elemen null | Elemen kosong |",
            "| --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for role, entry in validation["tables"].items():
        for name, counts in entry["lists"].items():
            length = (
                f"{counts['min_length']}–{counts['max_length']}"
                if counts["min_length"] is not None
                else "—"
            )
            result.append(
                f"| `{role}.{name}` | {length} | {counts['null_lists']} | {counts['empty_lists']} "
                f"| {counts['null_items']} | {counts['empty_items']} |"
            )
    groups = duplicates["job_description_groups"]
    exact = duplicates.get("exact_content_different_id")
    result += [
        "",
        "## Duplikasi",
        "",
        f"Terdapat **{number(groups['distinct_groups'])}** kelompok deskripsi lowongan "
        "yang dinormalisasi. "
        f"Sebanyak {number(groups['duplicate_groups'])} kelompok memiliki lebih dari satu ID, "
        f"dengan {number(groups['extra_records'])} baris di luar perwakilan pertama "
        f"dan ukuran maksimum {groups['largest_group']}.",
    ]
    if exact:
        for role in ("resumes", "jobs"):
            entry = exact[role]
            result.append(
                f"- {role} memiliki {number(entry['duplicate_groups'])} kelompok identik setelah "
                f"ID dikeluarkan, dengan {number(entry['extra_records'])} baris tambahan."
            )
    result.extend(
        [
            "",
            "Seluruh ID valid dipertahankan. Laporan JSON mencatat jenis duplikasi, hash, dan ID.",
            "",
        ]
    )
    issues = validation["issue_counts"]
    relationships = validation["relationships"]
    result.extend(
        [
            "## Relasi dan pasangan positif",
            "",
            f"- **{number(relationships['valid_unique_pairs'])}** pasangan unik berlabel `1` "
            "dari daftar relevansi sumber.",
            f"- {issues.get('orphan_job', 0)} job yatim, "
            f"{issues.get('orphan_resume', 0)} CV yatim, dan "
            f"{issues.get('duplicate_positive_pair', 0)} referensi pasangan positif berulang.",
            f"- {number(relationships['unique_resumes_referenced'])} CV terhubung dan "
            f"{number(relationships['unreferenced_resumes'])} CV tanpa penilaian positif "
            "pada sumber. "
            f"{number(relationships['jobs_without_match_record'])} lowongan "
            "tidak memiliki baris matches.",
            "- Distribusi pasangan per lowongan: "
            + ", ".join(
                f"{k} positif pada {number(v)} lowongan"
                for k, v in sorted(
                    relationships["positives_per_job_distribution"].items(), key=lambda x: int(x[0])
                )
            )
            + ".",
            "- Pasangan di luar daftar relevansi berstatus unjudged. "
            "Label positif hanya diberikan pada relasi yang tercatat.",
            "",
            "## Statistik CV, lowongan, dan skill",
            "",
            f"Data mencakup {transformed['resume_roles']} peran CV dan "
            f"{transformed['job_titles']} judul lowongan.",
        ]
    )
    years = transformed["experience_years"]
    if years:
        values = [int(key) for key in years]
        result.append(
            f"Pengalaman berada pada rentang {min(values)}–{max(values)} tahun "
            f"dengan rata-rata {transformed['experience_mean']:.2f} tahun."
        )
    result += [
        f"Kosakata berisi **{transformed['canonical_skills']}** skill kanonis dan "
        f"{transformed['reviewed_alias_count']} alias yang ditinjau.",
        "",
        "| Sumber | Ejaan unik sebelum normalisasi | Skill kanonis unik | Kemunculan |",
        "| --- | ---: | ---: | ---: |",
    ]
    for column, source_key in (
        ("skills", "resume_frequency"),
        ("must_have_skills", "required_frequency"),
        ("nice_to_have_skills", "optional_frequency"),
    ):
        data = transformed["skill_distributions"][source_key]
        result.append(
            f"| `{column}` | {transformed['raw_distinct_skills'][column]} | {data['distinct']} "
            f"| {number(data['occurrences'])} |"
        )
    result += [
        "",
        "## Partisi internal dan kebocoran",
        "",
        f"Seluruh input berasal dari split `{split['source_split']}` sumber. "
        f"Partisi internal memakai seed **{split['random_seed']}** dan mengelompokkan lowongan "
        "berdasarkan deskripsi yang dinormalisasi.",
        "",
        "| Partisi | Kelompok job | Job | Bagian job | Pasangan positif | CV unik |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in PARTITIONS:
        data = split["counts"][name]
        result.append(
            f"| {name} | {number(data['job_groups'])} | {number(data['jobs'])} "
            f"| {data['actual_job_share']:.2%} | {number(data['positive_pairs'])} "
            f"| {number(data['unique_resumes'])} |"
        )
    result.extend(
        ["", "| Irisan | Kelompok job | Job ID | CV ID |", "| --- | ---: | ---: | ---: |"]
    )
    for key, count in split["resume_overlap"].items():
        label = key.replace("__", " ∩ ") if key != "all_three" else "Ketiga partisi"
        result.append(
            f"| {label} | {split['job_content_overlap'][key]} | "
            f"{split['job_id_overlap'][key]} | {number(count)} |"
        )
    result.extend(
        [
            "",
            "Partisi ini mengukur generalisasi terhadap deskripsi lowongan baru. "
            "CV dapat muncul di lebih dari satu partisi, sehingga evaluasi kandidat baru "
            "memerlukan rancangan terpisah.",
            "",
            "## Keterbatasan dan tindak lanjut",
            "",
            "- Dataset sintetis berbahasa Inggris. "
            f"Terdapat {transformed['distinct_experience_bullet_lists']} pola bullet pengalaman, "
            f"{transformed['distinct_responsibility_lists']} pola tanggung jawab, dan "
            f"{transformed['distinct_requirement_lists']} pola persyaratan unik pada data ini.",
            "- Positif mengikuti definisi relevansi sumber. "
            "Evaluasi negatif memerlukan penilaian tersendiri.",
            "- Gunakan snapshot ini sebagai bahan uji parsing dan ekstraksi skill. "
            "Buat evaluasi kandidat baru secara terpisah apabila dibutuhkan.",
            "",
            "## Visualisasi",
            "",
        ]
    )
    report_directory = settings.output("report").parent
    for entry in figures:
        path = settings.output_root / entry["path"]
        link = relpath(path, report_directory).replace("\\", "/")
        result.append(f"- [{path.stem.replace('_', ' ')}]({link})")
    return "\n".join(result)
