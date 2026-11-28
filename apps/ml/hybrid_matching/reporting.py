"""Generate figures and Markdown directly from saved validation and test results."""

from collections.abc import Callable
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from apps.ml.artifacts import atomic_path, read_json, verify_artifact, write_text
from apps.ml.matching.config import CUTOFFS
from apps.ml.matching.evaluation import METRICS, MIB
from apps.ml.settings import PipelineError

from .registry import load_version

NAMES = {
    "baseline_skill": "Baseline skill",
    "baseline_tfidf": "Baseline TF-IDF",
    "baseline_word": "Baseline word",
    "baseline_char": "Baseline char",
    "baseline_rrf": "Baseline RRF",
    "semantic_e5": "Semantic E5",
    "semantic_minilm": "Semantic MiniLM",
    "semantic_skill": "Semantic + Skill",
    "semantic_lexical": "Semantic + Lexical",
    "semantic_skill_lexical": "Semantic + Skill + Lexical",
    "full_hybrid": "Full Hybrid",
    "hybrid_rrf": "Hybrid RRF",
}
METRIC_LABELS = {
    "recall": "Recall",
    "hit_rate": "Hit Rate",
    "mrr": "MRR",
    "map": "MAP",
    "ndcg": "nDCG",
}
PRIMARY = (
    "baseline_skill",
    "baseline_tfidf",
    "baseline_word",
    "baseline_rrf",
    "semantic_minilm",
    "semantic_e5",
    "full_hybrid",
    "hybrid_rrf",
)
FIELDS = ("semantic", "skill", "lexical", "structured")


def name_of(name: str) -> str:
    return NAMES.get(name, name.replace("_", " ").capitalize())


def values(table: dict, name: str, k: int, metric: str) -> float:
    return table[name]["metrics"][str(k)]["macro"][metric]


def metric_tables(table: dict) -> list[str]:
    rows = []
    for metric in METRICS:
        header = " | ".join(f"{METRIC_LABELS[metric]}@{k}" for k in CUTOFFS)
        rows.extend([f"| Model | {header} |", "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for name in table:
            points = " | ".join(f"{values(table, name, k, metric):.4f}" for k in CUTOFFS)
            rows.append(f"| {name_of(name)} | {points} |")
        rows.append("")
    return rows


def validation_tables(validation: dict) -> list[str]:
    rows = [
        "## Validasi dan konfigurasi",
        "",
        "Aturan seleksi memakai macro Recall@20, kemudian MRR@20 dan urutan grid.",
        "| Model | Grid / konfigurasi | Recall@20 | MRR@20 | Terpilih |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for model, trials in validation["semantic_trials"].items():
        for i, item in enumerate(trials):
            obs = item["metrics"]["20"]["macro"]
            rows.append(
                f"| {model} | Field {i} | {obs['recall']:.4f} | {obs['mrr']:.4f} | "
                f"{'Ya' if item['selected'] else ''} |"
            )
    for group, trials in validation["weight_trials"].items():
        for item in trials:
            plan = item["plan"]
            obs = item["metrics"]["20"]["macro"]
            lexical = plan["channels"].get("lexical", "-")
            choice = f"{plan['strategy']} / {plan['grid_index']} / {lexical}"
            rows.append(
                f"| {name_of(group)} | {choice} | {obs['recall']:.4f} | {obs['mrr']:.4f} | "
                f"{'Ya' if item['selected'] else ''} |"
            )
    rows += ["", "Metrik semua metode terpilih pada validasi tersedia di JSON.", ""]
    if validation["unavailable"]:
        rows.extend(
            [
                "Model yang tidak dapat dievaluasi",
                "",
                *[f"- {name} · {message}" for name, message in validation["unavailable"].items()],
                "",
            ]
        )
    return rows


def paired_table(test: dict) -> list[str]:
    boot = test["bootstrap"]
    lines = [
        "## Paired bootstrap",
        "",
        f"{boot['samples']:,} resample, {boot['groups']} kelompok deskripsi, "
        f"dan {boot['jobs']} lowongan. Nilai adalah selisih proporsi atau skor MRR.",
        "",
        "| Selisih | Recall@20 | CI 95% Recall | MRR@20 | CI 95% MRR |",
        "| --- | ---: | --- | ---: | --- |",
    ]
    for label, r in boot["paired"]["recall"].items():
        m = boot["paired"]["mrr"][label]
        lines.append(
            f"| {label.replace('_', ' ')} | {r['estimate']:+.4f} | {ci(r['ci'])} | "
            f"{m['estimate']:+.4f} | {ci(m['ci'])} |"
        )
    lines += ["", "| Model | CI 95% Recall@20 | CI 95% MRR@20 |", "| --- | --- | --- |"]
    for label, r in boot["methods"]["recall"].items():
        m = boot["methods"]["mrr"][label]
        lines.append(f"| {name_of(label)} | {ci(r['ci'])} | {ci(m['ci'])} |")
    return [
        *lines,
        "",
        "Resample memperlakukan kelompok utuh sebagai unit. "
        "Daya statistik terbatas dengan 24 kelompok test dan interval tanpa koreksi berganda.",
        "Dua kontras tambahan terhadap TF-IDF dan word dihitung dari ranking test tersimpan "
        "setelah evaluasi beku sebagai analisis eksploratif.",
        "",
    ]


def ci(bounds) -> str:
    return f"[{bounds[0]:.4f}, {bounds[1]:.4f}]"


def performance(test: dict, version: dict) -> list[str]:
    lines = [
        "## Profil CPU dan model lokal",
        "",
        "| Encoder (revisi) | Dimensi | Model (MiB) | Embedding (MiB) |"
        " Muat (s) | CV (s) | Job (s) | Batch |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    batch_notes = []
    for name, row in test["embedding_profiles"].items():
        model = row["signature"]["model"]
        lines.append(
            f"| {name} (`{model['revision'][:12]}`) | {row['dimension']} | "
            f"{row['model_bytes'] / MIB:.1f} | {row['embedding_bytes'] / MIB:.1f} | "
            f"{row['loading']['seconds']:.3f} | {row['encoding']['resume']['seconds']:.3f} | "
            f"{row['encoding']['job']['seconds']:.3f} | {row['batch_size']} |"
        )
        batches = ", ".join(
            f"{record['batch_size']}={record['texts_per_second']:.1f} teks/detik"
            for record in row["batch_probe"]
        )
        unique = row["unique_texts"]
        batch_notes.append(
            f"- {name} · {batches}. Teks unik CV {unique['resume']}, job {unique['job']}."
        )
    lines.extend(["", *batch_notes, ""])
    lines.extend(
        [
            "| Tahap sinyal hybrid | Waktu (s) | Peak RSS sampel (MiB) |",
            "| --- | ---: | ---: |",
        ]
    )
    for name, row in test["profiles"].items():
        elapsed = row["seconds"]
        peak = row["rss_peak_sampled_bytes"] / MIB
        lines.append(f"| {name} | {elapsed:.3f} | {peak:.1f} |")
    lines.extend(
        [
            "",
            "| Model | Waktu tahap evaluasi ranking (s) | Peak RSS sampel (MiB) |",
            "| --- | ---: | ---: |",
        ]
    )
    for name, row in (test["baseline"] | test["results"]).items():
        runtime = rank_runtime(name, row)
        lines.append(
            f"| {name_of(name)} | {runtime['seconds']:.3f} | "
            f"{runtime['rss_peak_sampled_bytes'] / MIB:.1f} |"
        )
    lines += [
        "",
        "Baseline mencakup query pada indeks yang telah disiapkan. Hybrid memakai matriks "
        "sinyal yang dihitung terpisah dan dipakai ulang pada grid. RSS adalah pengukuran satu "
        "proses, termasuk cache yang sudah berada di memori. Angka ini memisahkan biaya ranking "
        "dari pembentukan sinyal dan encoding, dengan kondisi pengukuran yang berbeda.",
        "",
        f"Batch similarity `{version['config']['score_batch_size']}` lowongan. "
        "Penilaian memakai CPU dan file embedding riset float32 dengan pemetaan ID eksplisit.",
        "",
    ]
    return lines


def rank_runtime(name: str, row: dict) -> dict:
    return row["runtime"]["query"] if name.startswith("baseline_") else row["runtime"]


def narrative(validation: dict, test: dict, version: dict) -> str:
    combined = test["baseline"] | test["results"]
    first = test["best"]
    full = version["plans"]["full_hybrid"]
    paired = test["bootstrap"]["paired"]["recall"]["full_hybrid_minus_tfidf"]
    rrf = test["bootstrap"]["paired"]["recall"]["hybrid_rrf_minus_baseline_rrf"]
    rows = [
        "# Hasil eksperimen Hybrid AI Resume–Job Matching",
        "",
        f"Versi beku `{version['version']}`. Encoder terpilih **{version['selected_semantic']}**.",
        f"Full Hybrid memakai `{full['strategy']}`, "
        f"kanal leksikal `{full['channels']['lexical']}`, "
        f"dan bobot {full['weights']}.",
        "",
        f"Test mencakup {test['bootstrap']['jobs']:,} lowongan dan "
        f"{combined['full_hybrid']['known_positive_pairs']:,} pasangan positif tercatat "
        f"pada pool {combined['full_hybrid']['candidates_per_job']:,} CV.",
        "Semua metrik bersifat observed-positive. Pasangan lain tetap unjudged. "
        "Gain pada MAP/nDCG dibangun dari label positif yang tersedia.",
        "",
        f"Recall@20 tertinggi teramati pada **{name_of(first['recall@20'])}**. "
        f"MRR@20 tertinggi pada **{name_of(first['mrr@20'])}** dan Recall@100 tertinggi "
        f"pada **{name_of(first['recall@100'])}**.",
        f"Selisih Recall@20 Full Hybrid terhadap baseline TF-IDF {paired['estimate']:+.4f} "
        f"dengan CI 95% {ci(paired['ci'])}. Selisih Hybrid RRF terhadap baseline RRF "
        f"{rrf['estimate']:+.4f} dengan CI 95% {ci(rrf['ci'])}.",
        "",
        *validation_tables(validation),
        "## Test dan ablation",
        "",
        *metric_tables(combined),
        *paired_table(test),
        *performance(test, version),
        "## Verifikasi dan keterbatasan",
        "",
        f"Top-{test['reload']['top_k']} pada `{test['reload']['job_id']}` menghasilkan fingerprint "
        f"`{test['reload']['ranking_sha256']}` sebelum dan sesudah reload.",
        f"Irisan kelompok lowongan {test['overlap']['job_content_overlap']}. "
        f"Irisan CV {test['overlap']['resume_overlap']}.",
        "",
        "Benchmark mengukur pencarian pada deskripsi lowongan yang dipisahkan menurut hash "
        "teks pada pool CV bersama. Data sintetis berbahasa Inggris memakai pola berulang. "
        "Evaluasi penggunaan bahasa Indonesia, kandidat baru dan relevansi pada aplikasi nyata "
        "membutuhkan data serta penilaian tambahan.",
        "",
        "## Grafik",
        "",
        *[
            f"- [{label}](../models/hybrid_matching/visualizations/{label}.png)"
            for label in FIGURES
        ],
    ]
    return "\n".join(rows)


def trend(test, metric: str):
    combined = test["baseline"] | test["results"]
    fig, ax = plt.subplots(figsize=(8.7, 5.2))
    for name in PRIMARY:
        if name in combined:
            points = [values(combined, name, k, metric) for k in CUTOFFS]
            ax.plot(CUTOFFS, points, marker="o", label=name_of(name))
    ax.set(
        title=f"{METRIC_LABELS[metric]} positif tercatat pada test",
        xlabel="K (jumlah CV teratas)",
        ylabel=f"Macro {METRIC_LABELS[metric]}",
        xticks=CUTOFFS,
    )
    ax.legend(fontsize=8, ncols=2)
    ax.grid(axis="y", alpha=0.24)
    return fig


def distribution(test, label: str):
    if label == "hybrid":
        values_ = test["results"]["full_hybrid"]["score_at_1"]
        xlabel = "Skor fusion normalisasi per query"
    else:
        values_ = test["distributions"][label]
        xlabel = "Cosine semantik mentah" if label == "semantic" else "Skor cakupan skill berbobot"
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    ax.hist(values_, bins=15, color="#5140bd")
    ax.set(
        title=f"Distribusi skor {label} tertinggi per lowongan", xlabel=xlabel, ylabel="Lowongan"
    )
    return fig


def ablation_chart(test):
    table = test["results"]
    labels = ("full_hybrid", *[f"without_{field}" for field in FIELDS])
    fig, ax = plt.subplots(figsize=(8.3, 4.4))
    ax.barh(
        [name_of(key) for key in labels],
        [values(table, key, 20, "recall") for key in labels],
        color=["#5140bd", *["#28927c"] * len(FIELDS)],
    )
    ax.set(title="Kontribusi komponen pada test", xlabel="Macro Recall@20 (proporsi)")
    ax.invert_yaxis()
    return fig


def resource_chart(test, mode: str):
    merged = test["baseline"] | test["results"]
    labels = [key for key in PRIMARY if key in merged]
    rows = [rank_runtime(key, merged[key]) for key in labels]
    vals = [
        row["seconds"] if mode == "runtime" else row["rss_peak_sampled_bytes"] / MIB for row in rows
    ]
    fig, ax = plt.subplots(figsize=(8.3, 4.8))
    ax.barh([name_of(key) for key in labels], vals, color="#267396")
    ax.set(
        title="Tahap evaluasi ranking pada test",
        xlabel="Waktu dinding (detik)" if mode == "runtime" else "Peak RSS proses (MiB)",
    )
    ax.invert_yaxis()
    return fig


FIGURES: dict[str, Callable] = {
    "recall_at_k": lambda test: trend(test, "recall"),
    "mrr_at_k": lambda test: trend(test, "mrr"),
    "semantic_distribution": lambda test: distribution(test, "semantic"),
    "skill_distribution": lambda test: distribution(test, "skill"),
    "hybrid_distribution": lambda test: distribution(test, "hybrid"),
    "ablation": ablation_chart,
    "runtime": lambda test: resource_chart(test, "runtime"),
    "memory": lambda test: resource_chart(test, "memory"),
}


def publish_report(output: Path, report_path: Path) -> None:
    version, _ = load_version("active", output=output)
    validation = read_json(verify_artifact(output, version["validation"]))
    test = read_json(output / "evaluation" / "test_results.json")
    if test["version"] != version["version"]:
        raise PipelineError("The test report does not match the active hybrid version.")
    for name, builder in FIGURES.items():
        figure = builder(test)
        try:
            path = output / "visualizations" / f"{name}.png"
            with atomic_path(path) as temp:
                figure.savefig(temp, format="png", dpi=144, bbox_inches="tight", facecolor="white")
        finally:
            plt.close(figure)
    write_text(report_path, narrative(validation, test, version))
    write_text(
        output / "README.md",
        (
            "# Hybrid matching artifacts\n\n"
            "See [architecture](../../docs/HYBRID_MATCHING_ARCHITECTURE.md) and "
            "[results](../../docs/HYBRID_EXPERIMENT_RESULTS.md).\n\n"
            "Embeddings and evaluations refer only to the synthetic research dataset. "
            "The active manifest identifies the inference configuration and local artifacts."
        ),
    )
    print(f"Saved {len(FIGURES)} hybrid figures and {report_path.name}.", flush=True)
