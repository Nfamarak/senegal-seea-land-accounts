"""
Shared figure style for the Senegal SEEA land accounts.
Import this before plotting so every panel is consistent.

Journal specs assumed (Land Use Policy / Elsevier):
  single column  90 mm    double column 190 mm
  minimum 300 dpi raster; vector preferred for non-map figures
  sans-serif, 8-9 pt labels, never below 7 pt

Colour choices and why:
  * Sequential data -> viridis. Perceptually uniform, colourblind-safe, and
    it survives greyscale printing, which matters because reviewers print.
  * Gains/losses -> RdBu or BrBG, centred at zero.
  * Land cover categories -> a hand-built palette following ESA CCI / CORINE
    convention (green = trees, red = artificial, blue = water) so readers in
    the field recognise the classes without consulting the legend.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt

MM = 1 / 25.4
SINGLE_COL = 90 * MM
DOUBLE_COL = 190 * MM
DPI = 400

# ---------------------------------------------------------------------
# Land cover palette - ESA CCI / CORINE convention
# ---------------------------------------------------------------------
COVER_COLORS = {
    "Artificial surfaces":        "#C4281B",   # red
    "Herbaceous crops":           "#E8C34A",   # wheat
    "Woody crops":                "#B08A2E",
    "Layered crops":              "#D4A840",
    "Grassland":                  "#C9DB6E",   # pale green-yellow
    "Tree cover":                 "#1E6B3A",   # dark green
    "Mangroves":                  "#0F9B8E",   # teal
    "Shrub cover":                "#8FBF5A",   # mid green
    "Wet shrub/herb":             "#5AC8D8",   # cyan
    "Sparse natural veg":         "#D7CDB8",
    "Barren land":                "#BFAE9B",
    "Snow & ice":                 "#F2F2F2",
    "Inland water":               "#2B6CB0",   # blue
    "Coastal water & intertidal": "#7FB3D5",
}

USE_COLORS = {
    "Agriculture":               "#E8C34A",
    "Forestry":                  "#1E6B3A",
    "Built-up & related":        "#C4281B",
    "Environmental functions":   "#5AC8D8",
    "Other":                     "#BFAE9B",
    "Inland waters":             "#2B6CB0",
    "Coastal water (extension)": "#7FB3D5",
}

# Evidence grades - deliberately NOT a rainbow. Darker = better evidenced.
GRADE_COLORS = {
    "A":   "#1A3D5C",   # wealth accounts + market corroboration
    "B":   "#3E7CA6",   # derived from published estimate
    "E":   "#7FB3D5",   # published regional price
    "E/I": "#A8C9E0",   # mixed
    "I":   "#D3D3D3",   # interpolated
    "C":   "#E0A458",   # proxy, no market basis
    "D":   "#C4281B",   # author estimate (none should remain)
}
GRADE_LABEL = {
    "A": "A · wealth accounts",
    "B": "B · derived from published estimate",
    "E": "E · published regional price",
    "E/I": "E/I · regional prices, part interpolated",
    "I": "I · interpolated",
    "C": "C · proxy, no market basis",
    "D": "D · author estimate",
}

# Abbreviations for small multiples, where full class names are wider than
# the panel and collide with the neighbouring axes.
COVER_SHORT = {
    "Artificial surfaces": "Artificial",
    "Herbaceous crops": "Crops",
    "Woody crops": "Woody crops",
    "Layered crops": "Layered",
    "Grassland": "Grassland",
    "Tree cover": "Tree",
    "Mangroves": "Mangrove",
    "Shrub cover": "Shrub",
    "Wet shrub/herb": "Wet veg",
    "Sparse natural veg": "Sparse veg",
    "Barren land": "Barren",
    "Snow & ice": "Snow",
    "Inland water": "Inland water",
    "Coastal water & intertidal": "Coastal",
}

USE_ORDER = ["Agriculture", "Forestry", "Built-up & related",
             "Environmental functions", "Other", "Inland waters",
             "Coastal water (extension)"]

GREY = "#4A4A4A"
LIGHT = "#E5E5E5"



# ---------------------------------------------------------------------
# LANGUAGE
# ---------------------------------------------------------------------
# LANG=fr renders every label, title and annotation in French. Class and
# land-use names change with it, so a French figure never carries an English
# legend. Default is English; an untranslated key falls back to English
# rather than failing, so adding a figure never breaks the French build.
import os as _os
LANG = _os.environ.get("LANG_FIG", "en").lower()

COVER_NAME_FR = {
    "Artificial surfaces": "Surfaces artificialisées",
    "Herbaceous crops": "Cultures herbacées",
    "Woody crops": "Cultures ligneuses",
    "Layered crops": "Cultures étagées",
    "Grassland": "Prairies",
    "Tree cover": "Couvert arboré",
    "Mangroves": "Mangroves",
    "Shrub cover": "Couvert arbustif",
    "Wet shrub/herb": "Végétation humide",
    "Sparse natural veg": "Végétation clairsemée",
    "Barren land": "Sols nus",
    "Snow & ice": "Neige et glace",
    "Inland water": "Eaux intérieures",
    "Coastal water & intertidal": "Eaux côtières et estran",
}
COVER_SHORT_FR = {
    "Artificial surfaces": "Artificiel", "Herbaceous crops": "Cultures",
    "Woody crops": "Ligneuses", "Layered crops": "Étagées",
    "Grassland": "Prairies", "Tree cover": "Arboré", "Mangroves": "Mangrove",
    "Shrub cover": "Arbustif", "Wet shrub/herb": "Vég. humide",
    "Sparse natural veg": "Clairsemée", "Barren land": "Sols nus",
    "Snow & ice": "Neige", "Inland water": "Eaux int.",
    "Coastal water & intertidal": "Côtier",
}
USE_NAME_FR = {
    "Agriculture": "Agriculture",
    "Forestry": "Foresterie",
    "Built-up & related": "Bâti et assimilé",
    "Environmental functions": "Fonctions environnementales",
    "Other": "Autres terres",
    "Inland waters": "Eaux intérieures",
    "Coastal water (extension)": "Eaux côtières (extension)",
}
GRADE_LABEL_FR = {
    "A": "A · comptes de patrimoine",
    "B": "B · dérivé d'une estimation publiée",
    "E": "E · prix régional publié",
    "E/I": "E/I · prix régionaux, en partie interpolés",
    "I": "I · interpolé",
    "C": "C · approximation, sans base de marché",
    "D": "D · estimation de l'auteur",
}

# Every user-visible string in figures.py, keyed on its English form.
TXT_FR = {
  # axes
  "Share of national total (%)": "Part du total national (%)",
  "Index, 2000 = 100": "Indice, 2000 = 100",
  "Net change 2000–2022 (thousand ha)": "Variation nette 2000–2022 (milliers d'ha)",
  "Area converted (ha, log scale)": "Superficie convertie (ha, échelle log)",
  "Area converted (ha, log)": "Superficie convertie (ha, log)",
  "Land cover in 2000": "Occupation des sols en 2000",
  "Land cover in 2022": "Occupation des sols en 2022",
  "Built-up area (thousand ha)": "Superficie bâtie (milliers d'ha)",
  "Built-up land price (thousand USD/ha, log)": "Prix du terrain bâti (milliers USD/ha, log)",
  "Composition effect (billion USD)": "Effet de composition (milliards USD)",
  "Class area (thousand ha, log)": "Superficie de la classe (milliers d'ha, log)",
  "Annualised change (thousand ha/yr)": "Variation annualisée (milliers d'ha/an)",
  "Share of mapped area (%)": "Part de la superficie cartographiée (%)",
  "Intervals in which the pixel changed class":
      "Intervalles où le pixel a changé de classe",
  "Share of all converted land (%)": "Part de l'ensemble des terres converties (%)",
  "Stock (bn USD)": "Stock (Md USD)",
  "Flow (bn USD)": "Flux (Md USD)",
  "Year": "Année",
  "from": "de", "to": "vers",
  # legends / series
  "Share of national land area": "Part de la superficie nationale",
  "Share of national land wealth": "Part du patrimoine foncier national",
  "Additions": "Augmentations", "Reductions": "Diminutions",
  "Opening": "Ouverture", "Closing": "Clôture", "Revaluation": "Réévaluation",
  "Class changed in": "Classe modifiée sur",
  "Land use unchanged": "Utilisation inchangée",
  "Already built-up in 2000": "Déjà bâti en 2000",
  # titles
  "Land area and land wealth are differently distributed":
      "Superficie et patrimoine foncier sont inégalement répartis",
  "What the monetary account rests on": "Sur quoi repose le compte monétaire",
  "A stable land system with one fast-growing category":
      "Un système foncier stable, avec une catégorie en forte croissance",
  "Relative change": "Variation relative",
  "Absolute change": "Variation absolue",
  "Land wealth is concentrated where land is scarce":
      "Le patrimoine foncier se concentre là où la terre est rare",
  "Land wealth (USD per ha)": "Patrimoine foncier (USD par ha)",
  "Built-up share of departmental wealth (%)":
      "Part du bâti dans le patrimoine départemental (%)",
  "A class-set break at 2000 defines the accounting period":
      "Une rupture de nomenclature en 2000 définit la période comptable",
  "Rate discontinuity": "Discontinuité des taux",
  "Transitions by accounting period (diagonal masked)":
      "Transitions par période comptable (diagonale masquée)",
  "SEEA Core Account 3, national": "Compte central 3 du SCEE, national",
  "Opening and closing stock — note the truncated axis":
      "Stocks d'ouverture et de clôture — noter l'axe tronqué",
  "Flows within each period": "Flux au sein de chaque période",
  "Where, and how often, mapped land cover changes":
      "Où, et à quelle fréquence, l'occupation des sols change",
  "Land-use change, 2000 to 2022": "Changement d'utilisation des terres, 2000–2022",
  "Land-use flows, 2000 to 2022": "Flux d'utilisation des terres, 2000–2022",
  "Where built-up land expanded": "Où le bâti s'est étendu",
  "Regional built-up price against extent":
      "Prix régional du bâti rapporté à l'étendue",
  "Departmental variation within régions, 2022":
      "Variation départementale au sein des régions, 2022",
  "highest": "maximum",
  # multi-line subtitles and notes
  "Gross transitions 2000–2022\ndiagonal (unchanged) masked":
      "Transitions brutes 2000–2022\ndiagonale (inchangé) masquée",
  "diagonal (unchanged) masked": "diagonale (inchangé) masquée",
  "band width proportional to area; faint bands are land that did not change":
      "largeur des bandes proportionnelle à la superficie ; les bandes pâles sont des terres inchangées",
  "negative = growth concentrated in lower-priced regions":
      "négatif = croissance concentrée dans les régions à bas prix",
  "marker size = contribution to national land wealth":
      "taille du symbole = contribution au patrimoine foncier national",
  "shared scale; the 2020–2022 panel spans two years, the others five":
      "échelle commune ; le panneau 2020–2022 couvre deux ans, les autres cinq",
  "régions ordered by median departmental land wealth per hectare":
      "régions classées par patrimoine foncier départemental médian par hectare",
  "each box is the distribution over periods; note the scale difference between panels":
      "chaque boîte est la distribution sur les périodes ; noter la différence d'échelle entre panneaux",
  "Net change (% of opening stock per year)":
      "Variation nette (% du stock d'ouverture par an)",
  "Gross flux (% of opening stock per year)":
      "Flux brut (% du stock d'ouverture par an)",
  "five-year product\n← | →\nannual product":
      "produit quinquennal\n← | →\nproduit annuel",
  "1995–2000\nanomalous in\nevery class":
      "1995–2000\nanormal dans\ntoutes les classes",
  "Built-up land: extent in 2000 and subsequent expansion":
      "Terrain bâti : emprise en 2000 et extension ultérieure",
  "Displayed at reduced resolution; built-up land is 0.65% of the territory and is exaggerated by rendering.":
      "Affiché en résolution réduite ; le bâti représente 0,65 % du territoire et son rendu est exagéré.",
  "Gross additions and reductions by land cover class":
      "Augmentations et diminutions brutes par classe d'occupation des sols",
  "Net change against gross flux by class, across the five accounting periods":
      "Variation nette et flux brut par classe, sur les cinq périodes comptables",
  "thousand ha": "milliers d'ha",
  "National land wealth (billion USD, {mode} 2020 prices)":
      "Patrimoine foncier national (milliards USD, prix {mode} 2020)",
  "constant": "constants", "current": "courants",
  # short land-use labels used in the Sankey
  "Built-up": "Bâti", "Environmental": "Fonctions env.",
  "Other": "Autres terres", "Inland waters": "Eaux intérieures",
  "Coastal water": "Eaux côtières", "Forestry": "Foresterie",
  "Land cover on the SEEA aggregated classification, {span}":
      "Occupation des sols selon la nomenclature agrégée du SCEE, {span}",
  "SEEA land use, {span}": "Utilisation des terres selon le SCEE, {span}",
  "Epochs before 2000 come from the five-yearly product, which does not share a class set with the annual series.":
      "Les millésimes antérieurs à 2000 proviennent du produit quinquennal, dont la nomenclature diffère de celle de la série annuelle.",
  "{n} classes appear only from 2000": "{n} classes n'apparaissent qu'à partir de 2000",
  "bn": "Md", "interval": "intervalle", "intervals": "intervalles",
  "of the mapped territory changed land use between 2000 and 2022":
      "du territoire cartographié a changé d'utilisation entre 2000 et 2022",
  "Converted to": "Converti en",
  "{a}% of the land,\n{b}% of the wealth":
      "{a} % du territoire,\n{b} % de la valeur",
  "Grassland assigned to Agriculture": "Prairies affectées à l'agriculture",
  "Grassland assigned to Other": "Prairies affectées aux autres terres",
}


def num(x, dec=1):
    """Format a number with the locale's decimal separator and thousands mark."""
    txt = f"{x:,.{dec}f}"
    if LANG == "fr":
        txt = txt.replace(",", "\u00a0").replace(".", ",")
    return txt


def pct(x, dec=1):
    return num(x, dec) + (" %" if LANG == "fr" else "%")


def t(s):
    """Translate a user-visible string. Falls back to English if untranslated."""
    return TXT_FR.get(s, s) if LANG == "fr" else s


def cover_name(en):
    return COVER_NAME_FR.get(en, en) if LANG == "fr" else en


def cover_short(en):
    return (COVER_SHORT_FR.get(en, en) if LANG == "fr"
            else COVER_SHORT.get(en, en))


def use_name(en):
    return USE_NAME_FR.get(en, en) if LANG == "fr" else en


def grade_label(g):
    return (GRADE_LABEL_FR.get(g, g) if LANG == "fr"
            else GRADE_LABEL.get(g, g))


def apply_style():
    mpl.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": DPI,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,        # embed as TrueType, editable in Illustrator
        "ps.fonttype": 42,
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 8,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9,
        "axes.titleweight": "bold",
        "axes.labelcolor": GREY,
        "axes.edgecolor": GREY,
        "axes.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "xtick.color": GREY,
        "ytick.color": GREY,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "legend.fontsize": 7.5,
        "legend.frameon": False,
        "grid.color": LIGHT,
        "grid.linewidth": 0.5,
        "lines.linewidth": 1.2,
    })


def panel_label(ax, letter, dx=-0.13, dy=1.04):
    """(a), (b)... in the corner. Journals want these on multi-panel figures."""
    ax.text(dx, dy, f"({letter})", transform=ax.transAxes,
            fontsize=9, fontweight="bold", va="top", ha="left")


def save(fig, path, formats=("pdf", "png")):
    # Journal versions carry their title in the caption, not on the image:
    # FIG_TITLES=0 removes the figure-level title (suptitle) before saving.
    if _os.environ.get("FIG_TITLES", "1") == "0" and fig._suptitle is not None:
        fig._suptitle.set_visible(False)
    for f in formats:
        fig.savefig(f"{path}.{f}")
    plt.close(fig)
    print(f"  -> {path}.{'/'.join(formats)}")
