#!/usr/bin/env python3
"""Build the scoping-review PDF.

Writes: docs/literature-path.pdf
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "literature-path.pdf"

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        ListFlowable,
        ListItem,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "reportlab"])
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        ListFlowable,
        ListItem,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

INK = colors.HexColor("#1a1a1a")
MUTED = colors.HexColor("#4a4a4a")
RULE = colors.HexColor("#b8b8b8")
HEAD_BG = colors.HexColor("#222222")
HEAD_FG = colors.HexColor("#f4f4f2")
ROW_A = colors.HexColor("#f4f4f2")
BOX_BG = colors.HexColor("#f3f3f0")
WARN_BG = colors.HexColor("#f6eee6")
GATE_BG = colors.HexColor("#eef2ea")
USABLE = 6.5 * inch
CHANGE_DATE = "2026-08-16"


def P(text: str, style: str, styles: dict) -> Paragraph:
    return Paragraph(text, styles[style])


def styles() -> dict:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "T", parent=base["Title"], fontName="Times-Bold", fontSize=13.5,
            leading=17, textColor=INK, alignment=TA_LEFT, spaceAfter=4,
        ),
        "sub": ParagraphStyle(
            "S", parent=base["Normal"], fontName="Times-Italic", fontSize=10,
            leading=13, textColor=MUTED, spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "M", parent=base["Normal"], fontName="Times-Roman", fontSize=8.5,
            leading=11, textColor=MUTED, spaceAfter=8,
        ),
        "abshead": ParagraphStyle(
            "AH", parent=base["Normal"], fontName="Times-Bold", fontSize=10,
            leading=13, textColor=INK, spaceBefore=4, spaceAfter=3,
        ),
        "h1": ParagraphStyle(
            "H1", parent=base["Heading1"], fontName="Times-Bold", fontSize=12,
            leading=15, textColor=INK, spaceBefore=11, spaceAfter=5,
        ),
        "h2": ParagraphStyle(
            "H2", parent=base["Heading2"], fontName="Times-Bold", fontSize=11,
            leading=14, textColor=INK, spaceBefore=9, spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "B", parent=base["BodyText"], fontName="Times-Roman", fontSize=10,
            leading=13.4, alignment=TA_JUSTIFY, textColor=INK, spaceAfter=7,
        ),
        "bullet": ParagraphStyle(
            "Bu", parent=base["BodyText"], fontName="Times-Roman", fontSize=10,
            leading=13, textColor=INK, leftIndent=12, spaceAfter=3,
        ),
        "cell": ParagraphStyle(
            "C", parent=base["Normal"], fontName="Times-Roman", fontSize=8,
            leading=10.5, textColor=INK,
        ),
        "cellh": ParagraphStyle(
            "CH", parent=base["Normal"], fontName="Times-Bold", fontSize=8,
            leading=10.5, textColor=HEAD_FG,
        ),
        "box": ParagraphStyle(
            "X", parent=base["BodyText"], fontName="Times-Roman", fontSize=9.5,
            leading=13, alignment=TA_JUSTIFY, textColor=INK,
        ),
        "ref": ParagraphStyle(
            "R", parent=base["Normal"], fontName="Times-Roman", fontSize=8.5,
            leading=11, textColor=INK, leftIndent=14, firstLineIndent=-14,
            spaceAfter=4,
        ),
    }


def bullets(items: list[str], st: dict) -> ListFlowable:
    return ListFlowable(
        [ListItem(Paragraph(x, st["bullet"]), leftIndent=14, bulletColor=INK) for x in items],
        bulletType="bullet", start="-", leftIndent=18,
        bulletFontName="Times-Roman", bulletFontSize=10, spaceAfter=6,
    )


def table(headers: list[str], rows: list[list[str]], st: dict, widths: list[float]) -> Table:
    cell, cellh = st["cell"], st["cellh"]
    data = [[Paragraph(h, cellh) for h in headers]]
    for row in rows:
        data.append([Paragraph(c, cell) for c in row])
    t = Table(data, colWidths=widths, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), HEAD_FG),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("GRID", (0, 0), (-1, -1), 0.3, RULE),
    ]
    for i in range(1, len(data)):
        if i % 2 == 1:
            cmds.append(("BACKGROUND", (0, i), (-1, i), ROW_A))
    t.setStyle(TableStyle(cmds))
    return t


def callout(text: str, st: dict, fill=BOX_BG) -> Table:
    inner = Table([[Paragraph(text, st["box"])]], colWidths=[USABLE - 8])
    inner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), fill),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("BOX", (0, 0), (-1, -1), 0.6, INK),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return inner


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.4)
    y = 0.55 * inch
    canvas.line(0.75 * inch, y + 12, 8.25 * inch, y + 12)
    canvas.setFont("Times-Roman", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        0.75 * inch, y,
        f"Wagner, Non-stationary convective extremes in the United States  ({CHANGE_DATE})",
    )
    canvas.drawRightString(8.25 * inch, y, str(doc.page))
    canvas.restoreState()


def build(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    st = styles()
    story = []

    story.append(P(
        "Non-stationary convective extremes in the United States: "
        "a scoping review of reports, environments, and models",
        "title", st,
    ))
    story.append(P("Samuel Wagner", "sub", st))
    story.append(P(f"Reference note, {CHANGE_DATE}.", "meta", st))

    story.append(P("Key takeaways", "h1", st))
    story.append(bullets([
        "Keep three objects separate: SPC reports, large-scale environments (CAPE, shear, SRH, STP), and climate-model responses (NDSEV days or synthetic storm proxies). Mixing them produces a fake 2050 tornado map.",
        "National annual tornado counts are a reporting series. The useful observational signal is spatial slope, plus an environmental covariate so a reporting artifact has to impersonate a physical field.",
        "Gensini and Brooks (2018): national totals roughly flat; Plains environments and reports trend down, Midwest and Southeast trend up; the maximum is still in the Great Plains; they left attribution open.",
        "Diffenbaugh et al. (2013): eastern U.S. severe-environment days increase in CMIP5; shear decreases mostly on low-CAPE days, so the product still rises. That is environments, not tornadoes.",
        "Roufa et al. (2026): convection-permitting synthetic SCS detections shift on the order of 100-300 km toward the Southeast by mid- to late century. Proxies (helicity, vertical velocity, reflectivity), one WRF-BCC/CESM chain, not SPC tornadoes.",
        "EVT in this literature is mostly outbreak size (Tippett et al. 2016). There is no spatial GPD of updrafts, and no PINN that jointly carries STP or EHI and a tail law.",
        "If I do empirical work later, start by reproducing the Gensini-Brooks Theil-Sen maps and a Tippett-style outbreak-tail fit on public SPC and NARR or ERA5. That is the observational target, not a 2050 caption.",
    ], st))

    story.append(P("Abstract", "abshead", st))
    story.append(P(
        "Popular accounts collapse three distinct scientific objects into the phrase "
        "Tornado Alley: the geography of Storm Prediction Center (SPC) reports, the "
        "climatology of large-scale environments that support severe convection, and the "
        "response of those environments, or of synthetic storm proxies, to greenhouse "
        "forcing. This scoping review maps those objects and the extreme-value and "
        "scientific-machine-learning methods applied at their edges. The search was "
        "iterative from a seed set of canonical papers. No effect sizes are pooled. "
        "National tornado totals are a poor climate series. Spatially varying slopes in "
        "reports and in the significant tornado parameter (STP) point east of the central "
        "Plains, while attribution remains open. Implicit climate models speak about "
        "environments, not tornadoes. The nearest mid-century explicit result is a "
        "convection-permitting census of synthetic severe-convective-storm detections. "
        "No paper reviewed here represents CAPE, helicity or STP, and a non-stationary "
        "Generalized Pareto tail as a coordinate neural field with an automatically "
        "differentiated residual. A first empirical step is stated: reproduce the "
        "Gensini-Brooks spatial slopes and a Tippett-style outbreak-tail analysis on "
        "public archives.",
        "body", st,
    ))
    story.append(P(
        "<b>Keywords:</b> tornado climatology; convective environments; significant tornado "
        "parameter; extreme value theory; physics-informed neural networks; non-stationary "
        "peaks over threshold.",
        "meta", st,
    ))

    story.append(P("Revisions", "h1", st))
    story.append(bullets([
        f"{CHANGE_DATE}: scoping review of observational geography, environmental covariates, "
        "implicit and explicit climate-model evidence, extreme-value analysis, and "
        "physics-informed machine learning.",
        f"{CHANGE_DATE}: key takeaways; later-work notes.",
    ], st))

    # ----- 1 -----
    story.append(P("1. Introduction and scope (2026-08-16)", "h1", st))
    story.append(P("1.1 Purpose", "h2", st))
    story.append(P(
        "The U.S. severe-convective literature is split across objects that do not share a "
        "single estimand: report climatology, reanalysis environments, implicit global-model "
        "severe-environment days, explicit convection-permitting storm proxies, outbreak-scale "
        "extreme-value analysis, and physics-informed machine learning. A scoping review is "
        "the appropriate form. It maps those objects, the archives they rest on, and the "
        "gaps between them. It does not pool Theil-Sen slopes with NDSEV days or updraft-helicity "
        "counts, and it does not claim exhaustive retrieval.",
        "body", st,
    ))
    story.append(P(
        "The questions in scope are what the published record has measured, which datasets "
        "those papers used, and what a later continuous field of environmental and tail "
        "parameters would be entitled to inherit. The review does not ask whether a named "
        "state will occupy the mode of tornado frequency in 2050. A continuous field that "
        "respects a stated two-dimensional convective-environment residual and a non-stationary "
        "peaks-over-threshold law remains a methods possibility. It is not a result of this paper.",
        "body", st,
    ))
    story.append(P("1.2 Sources", "h2", st))
    story.append(P(
        "The seed set is Brooks, Lee, and Craven (2003), Gensini and Brooks (2018), and "
        "Diffenbaugh, Scherer, and Trapp (2013), with forward citations into extreme-value "
        "analysis and scientific machine learning. Inclusion is topical. Full texts consulted "
        "for numerical statements: Gensini and Brooks (2018); Diffenbaugh, Scherer, and Trapp "
        "(2013); Brooks (2003) conference synthesis of the reanalysis-environment method; "
        "Elsner, Jagger, and Fricker (2016); Boulaguiem et al. (2022); Raissi, Perdikaris, "
        "and Karniadakis (2017); Roufa et al. (2026). Where a number comes only from an "
        "abstract, that is stated in the sentence.",
        "body", st,
    ))
    story.append(callout(
        "<b>If I pick this up later.</b> The clean first job is to recompute the Gensini and "
        "Brooks (2018) Theil-Sen maps of accumulated STP and of tornado reports on public "
        "archives (they used all ratings; EF1+ is a useful sensitivity). A second job is a "
        "peaks-over-threshold model of outbreak size following Tippett, Lepore, and Cohen "
        "(2016). If the east-of-95th-meridian STP sign pattern does not come back, there is "
        "no observational target for a later field.",
        st, GATE_BG,
    ))
    story.append(Spacer(1, 8))

    # ----- 2 -----
    story.append(P("2. Three objects the literature keeps apart", "h1", st))
    story.append(P(
        "Accounts of a migrating Tornado Alley routinely merge three questions. The papers "
        "do not.",
        "body", st,
    ))
    story.append(table(
        ["Object", "What can be observed", "What cannot"],
        [
            [
                "Geography of reported tornadoes",
                "Gridded SPC reports after a chosen start year, often with EF0 removed. Spatial slopes (Theil-Sen, bootstrap) and regional counts.",
                "A homogeneous climate series of tornadoes. The database is a reporting process (Verbout et al. 2006; Brooks and Doswell 2001).",
            ],
            [
                "Environments that support severe convection",
                "Reanalysis CAPE, bulk shear, storm-relative helicity (SRH), lifting condensation level (LCL), convective inhibition (CIN), and composites such as STP.",
                "A tornado. Environments overestimate occurrence because they omit initiation (Brooks et al. 2003; Gensini and Brooks 2018).",
            ],
            [
                "Response to greenhouse forcing",
                "CMIP ensembles and convection-permitting downscalings of CAPE, shear, NDSEV, or synthetic storm proxies.",
                "A count of future tornadoes. Global models do not resolve tornadoes. Implicit studies state this in the methods (Diffenbaugh et al. 2013; Lepore et al. 2021).",
            ],
        ],
        st, [1.55 * inch, 2.5 * inch, 2.45 * inch],
    ))
    story.append(Spacer(1, 6))
    story.append(P(
        "Gensini and Brooks (2018) close with the sentence that should govern language "
        "after this review: it was unclear whether the observed trends in tornado environment "
        "and report frequency were due to natural variability or altered by anthropogenic "
        "forcing. Coleman, Thompson, and Forbes (2024) document a later spatial and seasonal "
        "redistribution and argue it is not an artifact of visibility alone. They still do "
        "not deliver a 2050 map.",
        "body", st,
    ))

    # ----- 3 -----
    story.append(P("3. Observational geography of U.S. tornado reports", "h1", st))
    story.append(P("3.1 National totals versus regional slopes", "h2", st))
    story.append(P(
        "Gensini and Brooks (2018, <i>npj Climate and Atmospheric Science</i>) is the "
        "central modern paper on spatial trends. Using SPC tornado reports for 1979-2017 "
        "and North American Regional Reanalysis (NARR) STP, they find that national annual "
        "frequencies have remained relatively constant while spatially varying temporal "
        "trends have not. Negative tendencies appear in portions of the central and southern "
        "Great Plains. Robust positive trends appear in portions of the Midwest and Southeast. "
        "The paper is explicit that the maximum of U.S. tornado environment and report "
        "frequency remains in the Great Plains. The slope is down there and up along the "
        "Mississippi Valley and Midwest.",
        "body", st,
    ))
    story.append(P(
        "They estimate spatial slopes with Theil-Sen (insensitive to outliers) and test with "
        "Kendall's tau. No significant increase (decrease) in tornado environments is observed "
        "west (east) of the 95th meridian in their STP field. Seasonal decomposition matters: "
        "most of the decreasing STP trend across Texas is in March-May; much of the Great "
        "Plains decrease is in June-August; positive environment trends progress northward "
        "through the annual cycle.",
        "body", st,
    ))
    story.append(P("3.2 Earlier and later redistribution papers", "h2", st))
    story.append(P(
        "Agee, Larson, Childs, and Marmo (2016, <i>J. Appl. Meteor. Climatol.</i>) documented "
        "a spatial redistribution of U.S. tornado activity between 1954 and 2013. Summaries "
        "of that paper describe an eastward shift of the area of maximum activity from the "
        "southern Plains. Moore (2017, 2018) reported annual and seasonal regional trends and spatial "
        "characteristics of tornado days. Farney and Dixon (2015) and Guo, Wang, and Bluestein "
        "(2016) treated variability of occurrence. Brooks, Carbin, and Marsh (2014, "
        "<i>Science</i>) documented increased interannual variability of tornado occurrence "
        "rather than a simple national mean shift.",
        "body", st,
    ))
    story.append(P(
        "Coleman, Thompson, and Forbes (2024, <i>J. Appl. Meteor. Climatol.</i>) is the most "
        "recent comprehensive observational update cited here. Their abstract and the AMS "
        "landing page describe a western decline and an eastern increase, and they treat "
        "the shift as real after confronting visibility arguments. I did not consult the "
        "full PDF, so I do not hang design choices on their exact counts.",
        "body", st,
    ))
    story.append(P("3.3 Outbreaks, not only maps", "h2", st))
    story.append(P(
        "Tippett, Lepore, and Cohen (2016, <i>Science</i>) apply extreme-value analysis to "
        "outbreak size. Their abstract reports that outbreaks with many tornadoes are "
        "becoming more frequent, and faster so at the extreme end. The annual number of "
        "outbreaks need not rise for the tail of outbreak size to thicken. That is the first "
        "place in this literature where EVT is the right object, and it is applied to a "
        "scalar outbreak statistic, not to a spatial GPD field.",
        "body", st,
    ))
    story.append(P(
        "Exposure and impact sit one layer further out. Ashley (2007) and subsequent work "
        "by Ashley, Strader, Pingel, and Krmenec show that the Mid-South already maximizes "
        "casualties and that built-environment growth can dominate twenty-first-century "
        "disaster potential even if physical frequency is held fixed (Strader et al. 2017). "
        "Exposure can stay out of a methods note. A shifting environment field is not a "
        "damage forecast.",
        "body", st,
    ))

    # ----- 4 -----
    story.append(P("4. The tornado database as a measurement process", "h1", st))
    story.append(P(
        "Brooks and Doswell (2001) and Verbout, Brooks, Leslie, and Schultz (2006) are "
        "required reading before any network is pointed at SPC points. In the opened Brooks "
        "(2003) synthesis, U.S. official totals average about 600 reports per year in the "
        "1950s and about 1200 per year in the last decade of that discussion; the increase "
        "is concentrated in the weakest (F0) reports, and long-term trends in F1 and stronger "
        "are small at the national scale. Path-length and rating practices also change. "
        "Brooks (2003) states that tornadoes in the 1950s-1970s are "
        "likely overrated in damage relative to later practice (citing path-size work later "
        "published as Brooks 2004). Elsner, Jagger, and Fricker (2016) therefore "
        "put population density and a time trend into spatial count models as controls for "
        "the observing process, and they prefer a negative binomial to a Poisson because "
        "outbreaks cluster. Their long-term view delineates corridors where the expected "
        "annual rate exceeds two tornadoes per 10 000 km<sup>2</sup>, with a few counties "
        "in the Texas Panhandle and central Kansas above four per 10 000 km<sup>2</sup>.",
        "body", st,
    ))
    story.append(P("Practice that follows from those papers:", "body", st))
    story.append(bullets([
        "Prefer EF1+ (or significant tornadoes, EF2+) when the question is climate, not reporting (Coleman et al. 2024; Verbout et al. 2006).",
        "Never treat a raw county total as a homogeneous intensity.",
        "Use an environmental covariate in parallel with reports so that a reporting artifact has to impersonate a physical field (Gensini and Brooks 2018).",
        "Control for population or a secular observing term if the model is a count model (Elsner et al. 2016).",
    ], st))

    # ----- 5 -----
    story.append(P("5. Environmental covariates", "h1", st))
    story.append(P("5.1 The ingredients tradition", "h2", st))
    story.append(P(
        "Brooks, Lee, and Craven (2003, <i>Atmos. Res.</i>) is the ancestor of almost every "
        "later implicit climate paper. Because reports are spatially and temporally "
        "inhomogeneous, they estimate where significant severe thunderstorms are likely from "
        "reanalysis soundings. Primary discriminators between significant severe and "
        "non-severe environments: convective available potential energy (CAPE), 0-6 km bulk "
        "wind difference, and the 2-4 km lapse rate. Tornadic versus non-tornadic "
        "discriminators further include mixed-layer lifting condensation level, 0-1 km shear, "
        "and station elevation. The North American maximum in their tornadic-environment "
        "field is displaced somewhat east of the observed significant-tornado maximum. They "
        "state the limitation in plain language: the analysis measures where storms are "
        "likely to be severe if storms occur. It ignores initiation.",
        "body", st,
    ))
    story.append(P(
        "Rasmussen and Blanchard (1998) and Davies-Jones, Trapp, and Bluestein (2001) supply "
        "storm-relative helicity and the energy-helicity index used in operations. Hart and "
        "Korotky (1991) introduced EHI. The usual fixed-layer form is EHI = "
        "(CAPE &times; SRH) / 160000. Doswell and Schultz (2006) warn that "
        "composite indices are discriminators, not conservation laws. EHI can serve as an "
        "algebraic consistency check between CAPE and SRH heads. It is not the vorticity equation.",
        "body", st,
    ))
    story.append(P("5.2 Significant tornado parameter is the climatology workhorse", "h2", st))
    story.append(P(
        "Thompson, Edwards, Hart, Elmore, and Markowski (2003, <i>Wea. Forecasting</i>) "
        "constructed STP from Rapid Update Cycle proximity soundings as a discriminator of "
        "significant (F2+) tornado environments. Gensini and Brooks (2018) are explicit that, "
        "at the time of writing, STP had not previously been used to examine the covariant "
        "relationship with the U.S. tornado-report climatology. Their fixed-layer form, "
        "following Thompson et al. and written out in the opened Gensini-Brooks PDF, is",
        "body", st,
    ))
    story.append(callout(
        "STP = (SBCAPE / 1500) &times; ((2000 &minus; SBLCL) / 1000) &times; "
        "(SRH01 / 150) &times; (BWD06 / 20), "
        "using surface-based CAPE, surface-based LCL, 0-1 km storm-relative helicity, "
        "and 0-6 km bulk wind difference. They mask STP when CIN &ge; 50 J kg<sup>&minus;1</sup>. "
        "Annual accumulated diurnal-maximum STP from NARR explains 44 percent of the variance "
        "in annual U.S. tornado counts (their Fig. 1). Monthly skill is seasonal: roughly "
        "half the monthly variance in January, February, March, May, and December; 9 percent "
        "in August.",
        st,
    ))
    story.append(Spacer(1, 6))
    story.append(P(
        "Two caveats in that paper travel with the formula. First, STP was designed for "
        "right-moving supercells in the Great Plains, not for non-mesocyclone or "
        "quasi-linear-convective-system tornadoes that contribute more in the Southeast. "
        "Second, reports and STP disagree in places: Kansas reports rise where environments "
        "are neutral or down; portions of Arkansas and Louisiana show rising environments "
        "without matching report trends. They decline to invent a physical reason and point "
        "to initiation, STP bias, and report bias. A later field should leave that "
        "disagreement visible rather than force STP and reports to be identical.",
        "body", st,
    ))
    story.append(P("5.3 Monthly environmental regression", "h2", st))
    story.append(P(
        "Tippett, Sobel, Camargo, and Allen (2014, <i>J. Climate</i>) fit an empirical "
        "relation between monthly U.S. tornado activity and monthly environmental parameters. "
        "That paper, and the Tippett, Allen, Gensini, and Brooks (2015) review, are the "
        "correct citations for the statement that environments are the practical climate "
        "covariate because tornadoes are unresolved. They are not a license to treat a fitted "
        "monthly index as a differential residual. Allen et al. (2018) and Molina et al. "
        "(2018) further show that ENSO and Gulf of Mexico state move tornado environments "
        "at seasonal scale. A year-only embedding that ignores those covariates will leak "
        "seasonal climate into a time index.",
        "body", st,
    ))

    # ----- 6 -----
    story.append(P("6. Implicit climate-model evidence", "h1", st))
    story.append(P("6.1 The CAPE-shear compensation argument", "h2", st))
    story.append(P(
        "Trapp et al. (2007, <i>PNAS</i>) and Trapp, Diffenbaugh, and Gluhovsky (2009, "
        "<i>Geophys. Res. Lett.</i>) introduced NDSEV: the number of days on which a "
        "severe-environment threshold is met. Brooks (2013, <i>Atmos. Res.</i>) reviews the "
        "theoretical tension: CAPE is expected to increase with low-level moisture in a "
        "warmer climate; deep-layer shear is expected to decrease as the equator-to-pole "
        "temperature gradient relaxes. The sign of the product is not obvious a priori.",
        "body", st,
    ))
    story.append(P(
        "Diffenbaugh, Scherer, and Trapp (2013, <i>PNAS</i>) use ten "
        "CMIP5 models with subdaily three-dimensional fields under RCP8.5. They define a "
        "severe-environment day when (i) the product of 0-6 km shear (S06) and CAPE exceeds "
        "10 000, (ii) CAPE exceeds 100 J kg<sup>&minus;1</sup>, (iii) S06 exceeds "
        "5 m s<sup>&minus;1</sup>, and (iv) 6 km wind exceeds the lowest-model-level wind, "
        "with an additional 5 m s<sup>&minus;1</sup> floor on both winds following Trapp et al. "
        "(2007). CAPE is computed from a mixed parcel over the lowest 100 hPa at 00 UTC. "
        "They also track 0-1 km shear (S01) as a tornado-relevant ingredient after Thompson "
        "et al. (2003).",
        "body", st,
    ))
    story.append(P(
        "Findings inherited as environmental statements, not as tornado counts:",
        "body", st,
    ))
    story.append(bullets([
        "Ensemble-mean NDSEV increases over the eastern United States in all four seasons under RCP8.5. Spring has the largest absolute increase and the most consistent model agreement.",
        "Late-century spring increases exceed 2.4 days per season over much of the central United States and are robust (ensemble signal larger than one standard deviation of inter-model noise).",
        "Increases in spring and autumn regional-mean NDSEV emerge across the ensemble before mid-century of RCP8.5. The authors argue that pathways limiting warming to 2 &deg;C above preindustrial may still raise severe-environment occurrence.",
        "Seasonal-mean S06 decreases, but those decreases concentrate on low-CAPE days. Because the SEV threshold requires both ingredients, loss of high-shear / low-CAPE days barely reduces NDSEV. This is the paper's central mechanical result.",
        "The shift toward high CAPE is most concentrated on days with low CIN, which they interpret as more days supportive of the convective-hazard spectrum, with a possible increase in days supportive of tornadic storms.",
        "CMIP5 overproduces days with CAPE &gt; 4000 J kg<sup>&minus;1</sup> in a subset of models, especially in summer. Convective parameterization and vertical resolution are named as causes.",
    ], st))
    story.append(P(
        "They are explicit about what the calculation is not. CAPE, shear, and CIN are "
        "implicit indicators. Initiation is not represented. S06 and S01 do not capture "
        "hodograph curvature. Severe storms sometimes occur in low-CAPE / high-shear "
        "environments that their threshold down-weights. High-CAPE / high-shear days "
        "sometimes fail to produce storms when CIN is large.",
        "body", st,
    ))
    story.append(P("6.2 CMIP6 and later implicit work", "h2", st))
    story.append(P(
        "Lepore, Abernathey, Henderson, Allen, and Tippett (2021, <i>Earth's Future</i>) "
        "evaluate convective environments in CMIP6. Their abstract reports per-degree "
        "increases in severe-weather proxies, in particular CAPE &times; shear. They also "
        "released xcape for consistent CAPE diagnosis. Later bias papers (Chavas and Li; "
        "Gopalakrishnan et al. 2025) document systematic biases in CMIP6 historical U.S. "
        "severe-convective environments relative to reanalysis. CMIP6 fields used later "
        "would need an ERA5 bias correction before anyone plots a future hazard surface.",
        "body", st,
    ))
    story.append(P(
        "Taszarek, Allen, Brooks, Pilguj, and Czernecki (2021, <i>BAMS</i>) use a multi-decadal "
        "ERA5 record over the United States and Europe. Both continents show negative trends in the fraction of environments "
        "with likely convective initiation. The United States sees stronger CIN opposing "
        "CAPE increases; Europe sees low-level moisture supporting more thunderstorm activity. "
        "Modest increases in vertical wind shear and SRH appear over the Great Plains and "
        "northwestern Europe. This paper is why ERA5, not NARR, is the default modern "
        "reanalysis for a new study, and why CIN and an initiation proxy cannot be dropped "
        "from the feature vector.",
        "body", st,
    ))

    # ----- 7 -----
    story.append(P("7. Explicit convection-permitting evidence", "h1", st))
    story.append(P(
        "Trapp, Robinson, Baldwin, Diffenbaugh, and Schwedler (2011) and Gensini and Mote "
        "(2014, 2015) are the early dynamical-downscaling papers. Hoogewind, Baldwin, and "
        "Trapp (2017, <i>J. Climate</i>) is the standard citation for high-resolution insight "
        "on U.S. hazardous convective weather under climate change. Gensini and Brooks (2018) "
        "note that these methods reproduce spatial frequency and the timing of the boreal "
        "severe-weather peak, but that long model-derived climatologies are resource-intensive "
        "and that it is not yet clear the explanatory gain over environments justifies the "
        "cost for every question.",
        "body", st,
    ))
    story.append(P(
        "Roufa, Ashley, Haberlie, Corner, Hawthorne, Moeller, Gensini, and Michaelis "
        "(2026, <i>Int. J. Climatol.</i>, doi:10.1002/joc.70475) is the mid-century explicit "
        "paper of record for this review. They force WRF-ARW at "
        "3.75 km (convection-permitting) with bias-corrected CESM boundaries from Gensini "
        "et al. (2023). Epochs are 15 hydrologic years: historical 1990-2005, mid-century "
        "2040-2055, end-century 2085-2100, under RCP4.5 and RCP8.5. Severe convective storms "
        "are not tornadoes in the model. They are synthetic peril detections: coincident "
        "threshold exceedances of updraft helicity, upward or downward vertical velocity, "
        "and lowest-model-level reflectivity, calibrated on the historical epoch against SPC "
        "tornado, hail, and wind reports aggregated to an 80 km grid. They state the parcel "
        "relation for upward vertical velocity, w = sqrt(2 CAPE), as motivation for the "
        "updraft proxy, not as a PINN residual.",
        "body", st,
    ))
    story.append(P(
        "Results cited from the opened PDF, still as synthetic SCS, not as tornado counts:",
        "body", st,
    ))
    story.append(bullets([
        "Annual centroid of mean SCS days (masked at &ge; 1 day per year) shifts from the central Great Plains toward the Southeast by 121-227 km relative to 1990-2005, in every future epoch they ran (their Table 3).",
        "Seasonal vectors differ: winter remains on the Gulf Coast but moves east 127-267 km; spring moves east-northeast 114-250 km; summer moves east-southeast 150-321 km; autumn mostly southwest 186-253 km (END8.5 is the exception).",
        "They already compute the empirical analogue of a moving hazard region: a centroid plus a standard-deviational ellipse from the weighted spatial covariance of SCS days. Winter ellipse area increases 39-161 percent; spring 6.5-57 percent; summer 7-19 percent; autumn area contracts 38-45 percent and concentrates over the Deep South.",
        "High-impact days, defined as the 90th percentile of domain-wide daily synthetic detections, are 32-82 percent more frequent in future epochs. The historical 90th percentile is 452 detections per day; mid-century 544-554; end-century 566-660. Probability of exceeding the historical 90th rises from 10 percent to 18 percent in END8.5. That is a tail statement, not a GPD field.",
        "Most-unstable CAPE rises 17-56 percent; most-unstable CIN rises 10-35 percent, largest on the Plains in the warm season; annual-mean 0-6 km shear falls 2-5 percent, with seasonal overlap that still supports spring risk (the Diffenbaugh mechanism, now in an explicit model).",
        "They interpret the JJA Great Plains decrease and Midwest/Southeast/Northeast increase as persistence of the Gensini and Brooks (2018) eastward report/environment slope, and they cite Moore and McGuire (2019) for observed historical tornado-centroid migration.",
    ], st))
    story.append(P(
        "Two limits travel with those numbers. First, one convection-permitting chain "
        "(WRF-BCC / CESM) is not an ensemble of independent GCMs. Second, a calibrated "
        "UH/UVV/DVV proxy is still a proxy. Roufa et al. are the right comparison for a "
        "mid-century environment or synthetic-hazard trajectory. They are not a substitute "
        "for a first reproduction on SPC and ERA5, and they are not a 2050 tornado map. Haberlie et al. "
        "(2022) and Ashley et al. (2023) remain the earlier explicit end-century companions.",
        "body", st,
    ))

    # ----- 8 -----
    story.append(P("8. Extreme-value analysis", "h1", st))
    story.append(P(
        "Classical peaks-over-threshold theory (Balkema-de Haan-Pickands; Coles 2001) says "
        "exceedances of a high threshold converge to a Generalized Pareto distribution with "
        "scale sigma and shape xi. Non-stationary EVA in climate (Cheng, AghaKouchak, "
        "Gilleland, and Katz 2014, <i>Climatic Change</i>) lets those parameters depend on "
        "covariates. That is the statistical license for a field "
        "(xi, sigma, mu)(x, y, T, c). It is not a license to skip diagnostics.",
        "body", st,
    ))
    story.append(P(
        "What the tornado literature has actually done with EVT is narrower. Tippett et al. "
        "(2016) model the tail of outbreak size (PDF not opened; see &sect;3.3). Elsner and "
        "colleagues model counts and spatial rates with hierarchical statistics, not GPD "
        "fields of updrafts. There is, in the papers opened here, no fitted spatiotemporal "
        "GPD of violent updrafts over the United States, and no neural parameterization of "
        "one constrained by a vorticity residual.",
        "body", st,
    ))
    story.append(P(
        "Boulaguiem, Zscheischler, Vignotto, van der Wiel, and Engelke (2022, "
        "<i>Environmental Data Science</i>; arXiv:2111.00267), is the closest "
        "scientific-ML EVT paper in the seed set. evtGAN models spatial dependence of summer "
        "temperature maxima and winter precipitation maxima over western Europe, validated "
        "on a stationary 2000-year climate-model run. It beats a vanilla GAN and standard "
        "spatial-extremes baselines with about 50 years of data. It is not convective, not "
        "tornadic, and not physics-informed. The contribution of a later neural field cannot "
        "be \"we put a GPD in a network.\"",
        "body", st,
    ))

    # ----- 9 -----
    story.append(P("9. Physics-informed machine learning", "h1", st))
    story.append(P(
        "Raissi, Perdikaris, and Karniadakis (2017 arXiv:1711.10561; 2019, "
        "<i>J. Comput. Phys.</i> 378:686-707) define physics-informed neural networks: a "
        "network trained on data while a differential residual, obtained by automatic "
        "differentiation, is penalized. Kashinath et al. (2021, <i>Phil. Trans. R. Soc. A</i>) "
        "survey how those ideas have been used to emulate, downscale, and forecast weather "
        "and climate processes. Li et al. (2020) introduce Fourier neural operators as a "
        "data-driven baseline on grids. None of these papers treat tornadic environments or "
        "non-stationary GPD sections.",
        "body", st,
    ))
    story.append(P(
        "A two-dimensional Boussinesq vorticity-buoyancy residual is a legitimate PINN "
        "operator on an idealized domain. It is not the residual of a thunderstorm in NARR "
        "or ERA5, because those products already satisfy a much richer system and because "
        "climate time is the wrong clock for convective vorticity. Diffenbaugh et al. (2013) "
        "spend pages on that scale gap. If a later implementation writes "
        "R<sub>&zeta;</sub> = &epsilon; &part;&zeta;/&part;T + u &middot; &nabla;&zeta; "
        "&minus; (1/H) &part;C/&part;x &minus; &nu; &nabla;<sup>2</sup>&zeta;, the "
        "&epsilon; and the proxy torque need to be derived, and residual norms belong in the main table, "
        "not an appendix.",
        "body", st,
    ))
    story.append(callout(
        "<b>Gap.</b> This scoping exercise did not find a paper that (i) represents CAPE, "
        "SRH or STP, and a GPD tail as a coordinate neural field, (ii) penalizes a stated "
        "convective-environment residual with autograd, and (iii) evaluates recovery of a "
        "moving high-hazard level set under controlled non-stationarity, then transfers to "
        "ERA5 plus SPC exceedances. That is a methods gap. It is not evidence that Tornado "
        "Alley can be projected to 2050.",
        st, WARN_BG,
    ))
    story.append(Spacer(1, 8))

    # ----- 10 -----
    story.append(P("10. Synthesis", "h1", st))
    story.append(table(
        ["Established in the opened record", "Still open", "Not a result of this note"],
        [
            [
                "National tornado totals are a reporting series; F0 carries the secular rise (Brooks 2003 synthesis; Verbout et al. 2006).",
                "Whether the eastward report/STP slope is natural variability or anthropogenic (Gensini and Brooks 2018).",
                "A 2050 tornado map.",
            ],
            [
                "Spatially varying slopes: Plains down, Midwest/Southeast up, in both reports and NARR STP (Gensini and Brooks 2018).",
                "How much of the Southeast signal is QLCS rather than right-moving supercells (STP off-support).",
                "A trained PINN, residual table, or tail CRPS.",
            ],
            [
                "Implicit CMIP5: eastern U.S. NDSEV up; shear loss concentrated on low-CAPE days (Diffenbaugh et al. 2013).",
                "CMIP6 magnitude of CAPE &times; shear per &deg;C (Lepore et al. 2021, PDF not opened).",
                "Attribution of any later neural centroid to greenhouse forcing.",
            ],
            [
                "Explicit mid-century: synthetic SCS centroid 121-227 km toward the Southeast; 90th-percentile activity days more frequent (Roufa et al. 2026).",
                "Whether a second GCM chain would move the centroid the same distance.",
                "Identity of STP with tornado occurrence.",
            ],
            [
                "EVT-plus-neural generators exist for temperature and precipitation maxima (Boulaguiem et al. 2022). PINNs exist for PDEs (Raissi et al.).",
                "A PINN+GPD section on convective environments.",
                "Topology or ergodic theorems about the atmosphere.",
            ],
        ],
        st, [2.2 * inch, 2.15 * inch, 2.15 * inch],
    ))

    # ----- 11 -----
    story.append(P("11. How this literature would feed later work", "h1", st))
    story.append(P(
        "The notes below are a map from the papers onto work I might do later. They are "
        "not results.",
        "body", st,
    ))
    story.append(P("11.1 Archives the papers already used", "h2", st))
    story.append(table(
        ["Source", "What the papers used it for", "How I would use it", "Caveat"],
        [
            [
                "SPC Storm Data / SVRGIS<br/>spc.noaa.gov/wcm/#data",
                "Gensini and Brooks 2018; Agee et al. 2016; Coleman et al. 2024; Elsner et al. 2016; Tippett et al. 2016.",
                "Point events. Outbreak-size EVT as a scalar baseline. EF1+ as a sensitivity.",
                "F0 inflation, rating practice, urban oversampling, cluster dependence.",
            ],
            [
                "NARR, 3-hourly, 32 km<br/>rda.ucar.edu ds608.0",
                "Gensini and Brooks 2018 STP climatology, 1979-2017.",
                "Reproduction of their STP maps.",
                "Isobaric-to-AGL interpolation. Coarse. CIN mask.",
            ],
            [
                "ERA5, hourly, 0.25 deg<br/>CDS Copernicus",
                "Taszarek et al. 2021; later CMIP6 bias papers.",
                "Historical covariates: mixed-layer CAPE, 0-1 and 0-3 km SRH, 0-6 km shear, LCL, CIN, jet and Gulf SST.",
                "Reanalysis is not a sounding. Sharp caps are the weak variables (Brooks et al. 2003).",
            ],
            [
                "CMIP6 3-D subdaily plus xcape",
                "Lepore et al. 2021; Diffenbaugh et al. 2013 analogue in CMIP5.",
                "Covariate shift of an environment field after ERA5 bias correction.",
                "High-CAPE bias. No tornadoes in the model.",
            ],
            [
                "WRF-BCC / Roufa chain (if available)",
                "Roufa et al. 2026; Gensini et al. 2023.",
                "Mid-century comparison for centroids and high-activity days.",
                "One GCM chain. Proxies, not tornadoes.",
            ],
            [
                "Synthetic Lorenz-Rossby generator",
                "Not in the tornado literature. PINN and chaotic-dynamics practice (Raissi et al.; Lorenz 1963).",
                "Controlled non-stationarity so residual norms and tail scores have a known truth.",
                "Not the atmosphere. Not a 2050 map.",
            ],
        ],
        st, [1.45 * inch, 1.7 * inch, 1.7 * inch, 1.65 * inch],
    ))
    story.append(Spacer(1, 8))
    story.append(P("11.2 A natural order of work", "h2", st))
    story.append(P(
        "<b>Reproduction.</b> Recompute Gensini-Brooks STP and report Theil-Sen maps, and a "
        "Tippett-style outbreak GPD, on public archives. Gensini and Brooks used all ratings; "
        "EF1+ is a sensitivity. If the east-of-95th-meridian STP sign pattern does not return, "
        "stop and find out why.",
        "body", st,
    ))
    story.append(P(
        "<b>Methods test.</b> A controlled chaotic fluid is useful because residual norms, "
        "GPD QQ, Anderson-Darling, tail CRPS, and centroid error then have a known truth. "
        "A decade panel drawn from that fluid is an illustration of the method, not a "
        "climatology. Comparisons: Raissi et al.; Coles; Cheng et al. The hazard object is "
        "an STP or EHI field, not a class probability of a report.",
        "body", st,
    ))
    story.append(P(
        "<b>Historical transfer.</b> ERA5 covariates and SPC exceedances. Comparisons: "
        "Gensini and Brooks; Taszarek et al.; Elsner et al. Leave the Kansas versus "
        "Arkansas-Louisiana disagreement visible. A shuffled Gulf SST and jet at fixed year "
        "is a simple leakage check (Allen et al. 2018).",
        "body", st,
    ))
    story.append(P(
        "<b>Mid-century comparison.</b> Implicit: CMIP6 CAPE, shear, humidity, and jet after "
        "ERA5 bias correction (Diffenbaugh et al. 2013; Lepore et al. 2021). Explicit: Roufa "
        "et al. 2026 centroids and 90th-percentile days (121-227 km annual, southeastward, "
        "their Table 3). Honest caption: under this ensemble or this downscaling chain, the "
        "environment section moves thus. Not: Tornado Alley will be in Illinois in 2050.",
        "body", st,
    ))
    story.append(P("11.3 Baselines worth keeping", "h2", st))
    story.append(table(
        ["Baseline", "Taken from", "Why it is in the table"],
        [
            ["Theil-Sen STP and report slopes", "Gensini and Brooks 2018", "If a later field cannot match sign on the historical window, it has not learned the literature object."],
            ["Hierarchical spatial GPD or negative-binomial counts with a population or time control", "Coles; Elsner, Jagger, Fricker 2016", "Classical risk baseline. Beat it on tail CRPS or held-out AD, not on a prettier map."],
            ["Fourier MLP, MSE only", "coordinate-network control", "Removes physics and EVT."],
            ["Small FNO on the ERA5 grid", "Li et al. 2020", "Operator-learning control. No GPD head."],
            ["PINN without EVT", "Raissi et al. 2019", "Shows whether the tail loss is doing work."],
            ["evtGAN-style generator on environmental maxima", "Boulaguiem et al. 2022", "Shows whether the contribution is the residual-plus-section, or merely neural extremes."],
        ],
        st, [1.8 * inch, 1.8 * inch, 2.9 * inch],
    ))
    story.append(Spacer(1, 6))
    story.append(P(
        "Geometry language only earns its keep if the computation is actually done. The "
        "high-hazard region is a regular superlevel set; level-set speed is a diagnostic. "
        "Roufa et al. (2026) and Moore and McGuire (2019) already publish centroids and "
        "ellipses. Cheng et al. (2014) cover covariate-dependent GPD parameters. They do "
        "not introduce a Fisher-Rao fiber metric; that geometry would need a citation from "
        "the GPD information-matrix literature. Frozen-covariate ergodic averages of a "
        "synthetic drive can make a quasi-static EVT ansatz checkable. A small Ulam matrix "
        "on Lorenz-63 does not prove uniqueness of an atmospheric measure.",
        "body", st,
    ))

    # ----- 12 -----
    story.append(P("12. Language that stays close to the papers", "h1", st))
    story.append(P(
        "Gensini and Brooks wrote that it was unclear whether the trends were natural "
        "variability or anthropogenic. Diffenbaugh, Scherer, and Trapp wrote that even given "
        "CMIP5, initiation and storm-scale processes remain outside the implicit calculation. "
        "Tippett, Lepore, and Cohen wrote about outbreak tails, not county maps. A later "
        "methods paper should not sound more certain than those three sources.",
        "body", st,
    ))
    story.append(P(
        "Safe to say: reports and STP have trended down in parts of the Plains and up in "
        "parts of the Midwest and Southeast; CMIP ensembles show more eastern U.S. "
        "severe-thunderstorm <i>environments</i>; Roufa et al. show a southeastward shift of "
        "synthetic SCS detections under one convection-permitting chain. Easy to overclaim: "
        "an operational 2050 tornado map, a trained network that \"moved Tornado Alley,\" "
        "or a decade panel from a toy fluid captioned as climatology.",
        "body", st,
    ))

    # ----- 13 -----
    story.append(P("13. Conclusion", "h1", st))
    story.append(P(
        "The published record supports a spatially redistributing report and environment "
        "climatology, an implicit increase in eastern U.S. severe-thunderstorm environments "
        "under greenhouse forcing, and an explicit mid-century shift of synthetic SCS "
        "detections toward the Southeast. It does not support an operational 2050 tornado "
        "map. It also does not contain a physics-informed extreme-value neural field for "
        "convective environments. That is a methods gap, not a forecast. The first empirical "
        "step that follows from the map is a reproduction of the Gensini-Brooks slopes and "
        "of a Tippett-style outbreak-tail analysis on public archives.",
        "body", st,
    ))

    # ----- refs -----
    story.append(P("References", "h1", st))
    refs = [
        "Agee, E., J. Larson, S. Childs, and A. Marmo, 2016: Spatial redistribution of U.S. tornado activity between 1954 and 2013. <i>J. Appl. Meteor. Climatol.</i>, <b>55</b>, 1681-1697, doi:10.1175/JAMC-D-15-0342.1.",
        "Allen, J. T., M. J. Molina, and V. A. Gensini, 2018: Modulation of annual cycle of tornadoes by El Ni&ntilde;o-Southern Oscillation. <i>Geophys. Res. Lett.</i>, <b>45</b>, 5708-5717, doi:10.1029/2018GL077482.",
        "Ashley, W. S., 2007: Spatial and temporal analysis of tornado fatalities in the United States: 1880-2005. <i>Wea. Forecasting</i>, <b>22</b>, 1214-1228.",
        "Ashley, W. S., A. M. Haberlie, and V. A. Gensini, 2023: The future of supercells in the United States. <i>Bull. Amer. Meteor. Soc.</i>, <b>104</b>, E1-E21, doi:10.1175/BAMS-D-22-0027.1.",
        "Ashley, W. S., and S. M. Strader, 2016: Recipe for disaster: How the dynamic ingredients of risk and exposure are changing the tornado disaster landscape. <i>Bull. Amer. Meteor. Soc.</i>, <b>97</b>, 767-786.",
        "Boulaguiem, Y., J. Zscheischler, E. Vignotto, K. van der Wiel, and S. Engelke, 2022: Modelling and simulating spatial extremes by combining extreme value theory with generative adversarial networks. <i>Environ. Data Sci.</i>; arXiv:2111.00267.",
        "Brooks, H. E., 2004: On the relationship of tornado path length and width to intensity. <i>Wea. Forecasting</i>, <b>19</b>, 310-319.",
        "Brooks, H. E., 2013: Severe thunderstorms and climate change. <i>Atmos. Res.</i>, <b>123</b>, 129-138.",
        "Brooks, H. E., G. W. Carbin, and P. T. Marsh, 2014: Increased variability of tornado occurrence in the United States. <i>Science</i>, <b>346</b>, 349-352.",
        "Brooks, H. E., and C. A. Doswell III, 2001: Some aspects of the international climatology of tornadoes by damage classification. <i>Atmos. Res.</i>, <b>56</b>, 191-201.",
        "Brooks, H. E., J. W. Lee, and J. P. Craven, 2003: The spatial distribution of severe thunderstorm and tornado environments from global reanalysis data. <i>Atmos. Res.</i>, <b>67-68</b>, 73-94.",
        "Chavas, D. R., and F. Li, 2022: Biases in CMIP6 historical U.S. severe convective storm environments. <i>Geophys. Res. Lett.</i>, doi:10.1029/2022GL098527.",
        "Cheng, L., A. AghaKouchak, E. Gilleland, and R. W. Katz, 2014: Non-stationary extreme value analysis in a changing climate. <i>Climatic Change</i>, <b>127</b>, 353-369.",
        "Coleman, T. A., R. L. Thompson, and G. S. Forbes, 2024: A comprehensive analysis of the spatial and seasonal shifts in tornado activity in the United States. <i>J. Appl. Meteor. Climatol.</i>, <b>63</b>, 717-730, doi:10.1175/JAMC-D-23-0143.1.",
        "Coles, S., 2001: <i>An Introduction to Statistical Modeling of Extreme Values</i>. Springer.",
        "Davies-Jones, R., R. J. Trapp, and H. B. Bluestein, 2001: Tornadoes and tornadic storms. <i>Severe Convective Storms</i>, Meteor. Monogr., Amer. Meteor. Soc., 167-221.",
        "Diffenbaugh, N. S., M. Scherer, and R. J. Trapp, 2013: Robust increases in severe thunderstorm environments in response to greenhouse forcing. <i>Proc. Natl. Acad. Sci. USA</i>, <b>110</b>, 16361-16366, doi:10.1073/pnas.1307758110.",
        "Dixon, P. G., A. E. Mercer, J. Choi, and J. S. Allen, 2011: Tornado risk analysis: Is Dixie Alley an extension of Tornado Alley? <i>Bull. Amer. Meteor. Soc.</i>, <b>92</b>, 433-441.",
        "Doswell, C. A., III, and D. M. Schultz, 2006: On the use of indices and parameters in forecasting severe storms. <i>Electronic J. Severe Storms Meteor.</i>, <b>1</b> (3), 1-22.",
        "Elsner, J. B., T. H. Jagger, and T. Fricker, 2016: Statistical models for tornado climatology: Long and short-term views. <i>PLOS ONE</i>, <b>11</b>, e0166895, doi:10.1371/journal.pone.0166895.",
        "Farney, T. J., and P. G. Dixon, 2015: Variability of tornado climatology across the continental United States. <i>Int. J. Climatol.</i>, <b>35</b>, 2993-3006.",
        "Gensini, V. A., and H. E. Brooks, 2018: Spatial trends in United States tornado frequency. <i>npj Clim. Atmos. Sci.</i>, <b>1</b>, 38, doi:10.1038/s41612-018-0048-2.",
        "Gensini, V. A., and T. L. Mote, 2014: Estimations of hazardous convective weather in the United States using dynamical downscaling. <i>J. Climate</i>, <b>27</b>, 6581-6589.",
        "Gensini, V. A., and T. L. Mote, 2015: Downscaled estimates of late 21st century severe weather from CCSM3. <i>Climatic Change</i>, <b>129</b>, 307-321.",
        "Gopalakrishnan, D., C. Cuervo-Lopez, J. T. Allen, R. J. Trapp, and coauthors, 2025: A comprehensive evaluation of biases in convective storm parameters in CMIP6 models over North America. <i>J. Climate</i>, <b>38</b> (4), doi:10.1175/JCLI-D-24-0165.1.",
        "Gensini, V. A., A. M. Haberlie, and W. S. Ashley, 2023: Convection-permitting simulations of historical and possible future climate over the contiguous United States. <i>Climate Dyn.</i>, <b>60</b>, 109-126, doi:10.1007/s00382-022-06306-0.",
        "Guo, L., K. Wang, and H. B. Bluestein, 2016: Variability of tornado occurrence over the continental United States since 1950. <i>J. Geophys. Res. Atmos.</i>, <b>121</b>, 6943-6953.",
        "Hart, J. A., and W. Korotky, 1991: The SHARP workstation v1.50 users guide. NOAA/NWS, 30 pp.",
        "Haberlie, A. M., W. S. Ashley, and V. A. Gensini, 2022: Thunderstorm activity under intermediate and extreme climate change scenarios. <i>Geophys. Res. Lett.</i>, <b>49</b>, e2022GL098779.",
        "Hoogewind, K. A., M. E. Baldwin, and R. J. Trapp, 2017: The impact of climate change on hazardous convective weather in the United States: Insight from high-resolution dynamical downscaling. <i>J. Climate</i>, <b>30</b>, 10081-10100.",
        "Jagger, T. H., J. B. Elsner, and H. M. Widen, 2015: A statistical model for regional tornado climate studies. <i>PLOS ONE</i>, <b>10</b>, e0131876.",
        "Kashinath, K., and coauthors, 2021: Physics-informed machine learning: case studies for weather and climate modelling. <i>Phil. Trans. R. Soc. A</i>, <b>379</b>, 20200093.",
        "Lepore, C., R. Abernathey, N. Henderson, J. T. Allen, and M. K. Tippett, 2021: Future global convective environments in CMIP6 models. <i>Earth's Future</i>, <b>9</b>, e2021EF002277.",
        "Li, Z., N. Kovachki, K. Azizzadenesheli, B. Liu, K. Bhattacharya, A. Stuart, and A. Anandkumar, 2020: Fourier neural operator for parametric partial differential equations. arXiv:2010.08895.",
        "Lorenz, E. N., 1963: Deterministic nonperiodic flow. <i>J. Atmos. Sci.</i>, <b>20</b>, 130-141.",
        "Molina, M. J., J. T. Allen, and V. A. Gensini, 2018: The Gulf of Mexico and ENSO influence on subseasonal and seasonal CONUS winter tornado variability. <i>J. Appl. Meteor. Climatol.</i>, <b>57</b>, 2439-2463.",
        "Moore, T. W., 2017: On the temporal and spatial characteristics of tornado days in the United States. <i>Atmos. Res.</i>, <b>184</b>, 56-65.",
        "Moore, T. W., 2018: Annual and seasonal tornado trends in the contiguous United States and its regions. <i>Int. J. Climatol.</i>, <b>38</b>, 1582-1594.",
        "Moore, T. W., and M. P. McGuire, 2019: Using the standard deviational ellipse to document changes to the spatial dispersion of seasonal tornado activity in the United States. <i>npj Clim. Atmos. Sci.</i>, <b>2</b>, 21, doi:10.1038/s41612-019-0078-4.",
        "Raissi, M., P. Perdikaris, and G. E. Karniadakis, 2019: Physics-informed neural networks: A deep learning framework for solving forward and inverse problems involving nonlinear partial differential equations. <i>J. Comput. Phys.</i>, <b>378</b>, 686-707.",
        "Rasmussen, E. N., and D. O. Blanchard, 1998: A baseline climatology of sounding-derived supercell and tornado forecast parameters. <i>Wea. Forecasting</i>, <b>13</b>, 1148-1164.",
        "Roufa, C. M., W. S. Ashley, A. M. Haberlie, J. M. Corner, K. T. Hawthorne, L. K. Moeller, V. A. Gensini, and A. C. Michaelis, 2026: Projected mid- and late-century changes in severe convective storms across the United States from dynamically downscaled climate simulations. <i>Int. J. Climatol.</i>, <b>0</b>, e70475, doi:10.1002/joc.70475.",
        "Seeley, J. T., and D. M. Romps, 2015: The effect of global warming on severe thunderstorms in the United States. <i>J. Climate</i>, <b>28</b>, 2443-2458.",
        "Strader, S. M., W. S. Ashley, T. J. Pingel, and A. J. Krmenec, 2017: Observed and projected changes in United States tornado exposure. <i>Wea. Climate Soc.</i>, <b>9</b>, 109-123.",
        "Taszarek, M., J. T. Allen, H. E. Brooks, N. Pilguj, and B. Czernecki, 2021: Differing trends in United States and European severe thunderstorm environments in a warming climate. <i>Bull. Amer. Meteor. Soc.</i>, <b>102</b>, E296-E322, doi:10.1175/BAMS-D-20-0004.1.",
        "Thompson, R. L., R. Edwards, J. A. Hart, K. L. Elmore, and P. Markowski, 2003: Close proximity soundings within supercell environments obtained from the Rapid Update Cycle. <i>Wea. Forecasting</i>, <b>18</b>, 1243-1261.",
        "Tippett, M. K., J. T. Allen, V. A. Gensini, and H. E. Brooks, 2015: Climate and hazardous convective weather. <i>Curr. Climate Change Rep.</i>, <b>1</b>, 60-73.",
        "Tippett, M. K., C. Lepore, and J. E. Cohen, 2016: More tornadoes in the most extreme U.S. tornado outbreaks. <i>Science</i>, <b>354</b>, 1419-1423.",
        "Tippett, M. K., A. H. Sobel, S. J. Camargo, and J. T. Allen, 2014: An empirical relation between U.S. tornado activity and monthly environmental parameters. <i>J. Climate</i>, <b>27</b>, 2983-2999.",
        "Trapp, R. J., E. D. Robinson, M. E. Baldwin, N. S. Diffenbaugh, and B. R. Schwedler, 2011: Regional climate of hazardous convective weather through high-resolution dynamical downscaling. <i>Climate Dyn.</i>, <b>37</b>, 677-688.",
        "Trapp, R. J., N. S. Diffenbaugh, H. E. Brooks, M. E. Baldwin, E. D. Robinson, and J. S. Pal, 2007: Changes in severe thunderstorm environment frequency during the 21st century caused by anthropogenically enhanced global radiative forcing. <i>Proc. Natl. Acad. Sci. USA</i>, <b>104</b>, 19719-19723.",
        "Trapp, R. J., N. S. Diffenbaugh, and A. Gluhovsky, 2009: Transient response of severe thunderstorm forcing to elevated greenhouse gas concentrations. <i>Geophys. Res. Lett.</i>, <b>36</b>, L01703.",
        "Verbout, S. M., H. E. Brooks, L. M. Leslie, and D. M. Schultz, 2006: Evolution of the U.S. tornado database: 1954-2003. <i>Wea. Forecasting</i>, <b>21</b>, 86-93.",
    ]
    for r in refs:
        story.append(P(r, "ref", st))

    story.append(Spacer(1, 8))
    story.append(P(
        "Full texts used for numerical statements: Gensini and Brooks (2018); "
        "Diffenbaugh, Scherer, and Trapp (2013); Brooks (2003 conference synthesis); "
        "Elsner, Jagger, and Fricker (2016); Boulaguiem et al. (2022); Raissi, Perdikaris, "
        "and Karniadakis (2017); Roufa et al. (2026). Coleman, Lepore, Taszarek, and "
        "Tippett (2016) are cited from abstracts or landing pages where noted in the text.",
        "body", st,
    ))

    def _first(c, d):
        footer(c, d)
        c.saveState()
        c.restoreState()

    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.75 * inch,
        title="Non-stationary convective extremes in the United States: a scoping review",
        author="Samuel Wagner",
        subject=f"Scoping review ({CHANGE_DATE})",
    )
    doc.build(story, onFirstPage=_first, onLaterPages=footer)
    return path


if __name__ == "__main__":
    out = build(OUT)
    print(out)
    print("bytes", out.stat().st_size)
