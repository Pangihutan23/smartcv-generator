"""Create headless PNG figures from calculated dataset and split summaries."""

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, StrMethodFormatter

from apps.ml.artifacts import atomic_path, describe_artifact
from apps.ml.settings import PARTITIONS, Settings

PALETTE = ("#5140bd", "#217669", "#946320")


def histogram(settings: Settings, filename: str, title: str, x_label: str, counts: dict) -> dict:
    pairs = sorted((int(value), count) for value, count in counts.items())
    figure = Figure(figsize=(8, 4.8), layout="constrained")
    axes = figure.subplots()
    values, frequencies = zip(*pairs, strict=True) if pairs else ((), ())
    axes.bar(values, frequencies, color=PALETTE[0], width=0.68)
    axes.xaxis.set_major_locator(MaxNLocator(integer=True))
    if len(values) <= 15:
        axes.set_xticks(values)
    axes.set(title=title, xlabel=x_label, ylabel="Jumlah baris")
    axes.grid(axis="y", alpha=0.18, zorder=0)
    axes.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    return save(settings, filename, figure)


def save(settings: Settings, filename: str, figure: Figure) -> dict:
    target = settings.output("metadata", "visualizations/" + filename)
    FigureCanvasAgg(figure)
    with atomic_path(target) as temp:
        figure.savefig(temp, format="png", dpi=130, facecolor="white")
    figure.clear()
    return describe_artifact(settings.output_root, target)


def skills_chart(
    settings: Settings, filename: str, title: str, rows: list[dict], field: str
) -> dict:
    ranking = sorted(rows, key=lambda row: (-int(row[field]), row["normalized_name"]))[:12]
    figure = Figure(figsize=(9, 5.6), layout="constrained")
    axes = figure.subplots()
    axes.barh(
        [row["canonical_name"] for row in ranking],
        [int(row[field]) for row in ranking],
        color=PALETTE[0],
    )
    axes.invert_yaxis()
    axes.set(title=title, xlabel="Jumlah kemunculan")
    axes.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    axes.grid(axis="x", alpha=0.18, zorder=0)
    return save(settings, filename, figure)


def split_chart(settings: Settings, metric: dict, field: str, title: str, filename: str) -> dict:
    figure = Figure(figsize=(7.5, 4.7), layout="constrained")
    axes = figure.subplots()
    data = [metric["counts"][name][field] for name in PARTITIONS]
    bars = axes.bar(["Train", "Validasi", "Uji"], data, color=PALETTE, width=0.6)
    axes.bar_label(bars, labels=[format(value, ",").replace(",", ".") for value in data], padding=4)
    axes.set_ylim(0, max(data) * 1.17)
    axes.set(title=title, ylabel="Jumlah")
    axes.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    return save(settings, filename, figure)


def generate_visualizations(
    settings: Settings, statistics: dict, validation: dict, splits: dict, skills: list[dict]
) -> list[dict]:
    return [
        histogram(
            settings,
            "resume_experience.png",
            "Pengalaman kerja pada CV",
            "Tahun pengalaman",
            statistics["experience_years"],
        ),
        skills_chart(
            settings, "skill_frequency.png", "12 skill teratas di semua kolom", skills, "frequency"
        ),
        skills_chart(
            settings,
            "required_job_skills.png",
            "12 skill wajib teratas pada lowongan",
            skills,
            "required_frequency",
        ),
        histogram(
            settings,
            "positives_per_job.png",
            "Pasangan positif per lowongan",
            "Jumlah pasangan positif",
            validation["relationships"]["positives_per_job_distribution"],
        ),
        split_chart(
            settings, splits, "unique_resumes", "CV unik per partisi", "resumes_by_split.png"
        ),
        split_chart(settings, splits, "jobs", "Lowongan per partisi", "jobs_by_split.png"),
    ]
