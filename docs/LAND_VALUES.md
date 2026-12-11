# Land value sources: Senegal SEEA Core Account 3

Every unit value used in the monetary account, with its source, conversion and
evidence grade. Referenced from `scripts/seea_accounts_all_scales.py`.

The account is compiled in **constant 2020 FCFA** and converted to USD once, at
**575 FCFA/USD** (2020 annual average, 655.957 / 1.1422). Values sourced in USD
(agriculture, forestry, environmental functions, other) do not depend on the
rate; values sourced in FCFA (built-up land) do.
Conversion: `USD/ha = (FCFA/m²) × 10,000 ÷ 575`.

---

## Evidence grades

| Grade | Meaning |
|---|---|
| **A** | National wealth accounts, corroborated by recorded transactions where a land market exists |
| **B** | Derived from a published estimate by a documented calculation |
| **E** | Published price series or listing median for that specific region |
| **I** | Interpolated; no region-specific source located |
| **C** | Proxy borrowed from another class; no independent market basis (none remain) |
| **D** | Author estimate; no source (none remain) |

---

## Agriculture: 5,900 USD/ha · Grade A

**Derivation.** World Bank Changing Wealth of Nations (CWON): Senegal
agricultural land wealth = **55.523 billion USD** (2020, real chained 2019
USD). WDI agricultural land area = 9.43 million ha.
55.523 billion ÷ 9.43 million ha ≈ 5,888, rounded to 5,900.

Source: CWON database, indicator `WB_CWON_NW_NCA_REN`, Senegal, unit
`USD_REAL_CHAINED_2019`; https://data360.worldbank.org/en/dataset/WB_CWON

**Corroboration.** Senhectare publishes recorded *cession* transactions with
dossier references:

| Location | FCFA/ha | USD/ha |
|---|---|---|
| Thiès, Kanssankil (TN-29-924-M) | 4,500,000 | 7,826 |
| Thiès, Touba Toul (TN-28-724-M) | 4,489,000 | 7,807 |
| Thiès, Thiénaba (TN-3-1123-M) | 4,200,000 | 7,304 |
| Saint-Louis area (TD-17-626-M) | 3,350,000 | 5,826 |
| Touba Toul (TN-30-724-P) | 5,750,000 | 10,000 |

Observed range **5,826–10,000 USD/ha**. The account value sits at the low end
of the range. Source: https://senhectare.com/property_type/terrain-agricole/

---

## Built-up land: regional values

All sources price *terrain viabilisé* (serviced but unbuilt) or bare plots, so
these are land prices, not building values. Values are held in FCFA.

| Région(s) | FCFA/m² | USD/ha | Grade | Source |
|---|---|---|---|---|
| Dakar | 91,500 | 1,591,304 | E | Jiwall (2020); Loger-Dakar |
| Thiès | 25,000 | 434,783 | E | Sénégal Immobilier observatory |
| Saint-Louis, Louga | 12,500 | 217,391 | E | Jiwall (2020), Niayes zone |
| Ziguinchor | 14,000 | 243,478 | E | Loger-Dakar |
| Nine other régions | 6,100 | 106,087 | I | anchored below evidenced values |

**Dakar.** The région spans two markets: the city-wide average of
180,000 FCFA/m² (3.13 million USD/ha; Jiwall, 2020) and Diamniadio serviced
plots at 20,000–50,000 FCFA/m² (Loger-Dakar). An intermediate value is used.
A prime Fann listing (678,000 FCFA/m²) is excluded as an outlier.

**Thiès.** The best-documented figure: median 25,000 FCFA/m² over 15 land
listings with recorded surface; inter-quartile range 14,444 (periphery) to
30,769 (central) FCFA/m². Jiwall (2020) gives 35,000 FCFA/m² for the
Thiès–Mbour zone, consistent with Mbour's coastal market.

**Saint-Louis, Louga.** 10,000–15,000 FCFA/m² for the Niayes zone outside
Thiès–Mbour (Jiwall, 2020); midpoint adopted.

**Ziguinchor.** Serviced plots 8,000–20,000 FCFA/m², lower in nearby rural
communes; midpoint adopted.

**Other régions** (Diourbel, Kaolack, Kolda, Fatick, Tambacounda, Matam,
Sédhiou, Kaffrine, Kédougou). No region-specific listing series was located.
The value is set below the lowest evidenced value (12,500 FCFA/m²) and near a
recorded large-parcel peri-urban transaction at Thiénaba, Thiès
(6,000 FCFA/m²). This is the weakest value in the account; it carries
6.46 billion USD (4.5%) of 2022 land wealth.

Sources:
- https://jiwall.com/acheter-une-maison-en/ou-et-comment-acheter-un-terrain-au-senegal/
- https://www.loger-dakar.com/en/real-estate-in-diamniadio-ville-emergente-2/
- https://annonces-immobilieres-senegal.com/observatoire-prix-immobilier-senegal/
- https://www.espaceagro.com/prix-hectare/exp-prix-hectare.html

---

## Forestry: 2,455 USD/ha · Grade A

**Derivation.** CWON forest timber wealth ÷ forestry area, 2020:

`8.884 billion USD ÷ 3,619,456 ha = 2,455 USD/ha = 1,411,625 FCFA/ha`

Forestry area is the account's own 2020 stock (tree cover + mangroves), so
numerator and denominator share a spatial definition.

**Mangroves excluded.** CWON 2024 values mangroves (0.957 billion USD) by their
coastal flood-risk-reduction benefit, an ecosystem service rather than a land
or timber value. Mangrove land therefore carries the timber-based forestry
price; its protection value belongs to SEEA Ecosystem Accounting.

**Forest ecosystem services excluded.** CWON also values Senegal's forest
ecosystem services at **16.034 billion USD**: recreation, hunting and fishing
7.664; water services 5.707; non-wood forest products 2.663. These are
non-market flows and belong to SEEA-EA; including them in Core Account 3 would
double count.

Forestry has no land market in Senegal, so its grade A rests on the wealth
accounts alone.

---

## Other (rangeland, sparse vegetation, barren): 3,983 USD/ha · Grade B

`5,900 × (1 − 0.325) = 3,983 USD/ha`

A 25–40% discount for extensive land outside agricultural land statistics,
following Eurostat–OECD practice for thin markets; the midpoint is used.

| Discount | USD/ha |
|---|---|
| 25% | 4,425 |
| **32.5% (adopted)** | **3,983** |
| 40% | 3,540 |

The category covers 6.85 million ha (35% of the territory), so the range moves
national land wealth by about ±3 billion USD.

---

## Environmental functions (wetlands, wet shrub/herb): 445 USD/ha · Grade B

`17.8 USD/ha/yr ÷ 0.04 = 445 USD/ha`

Production value of Senegal River delta humid zones (Ly and Zein, 2009, IUCN;
cited in Manikowski and Strapasson, 2016, *Frontiers in Environmental Science*
4:18), measured at Diawling on the Mauritanian bank of the delta (2009 USD),
capitalised at 4%. This is a floor: it excludes flood regulation, carbon,
fisheries support and habitat.

| Discount rate | USD/ha |
|---|---|
| 3% | 593 |
| **4% (adopted)** | **445** |
| 5% | 356 |

---

## Inland waters and coastal water: 0 USD/ha

The land component of inland waters (lakebed, riverbed) is not traded and has
no observable price; the water resource is valued in its own SEEA-CF asset
account, not here. Coastal water and intertidal areas are reported as a
declared extension and not valued as land.

---

## Structures caveat (SEEA-CF para. 90)

Serviced plots include servicing infrastructure, a produced asset, which SEEA
requires to be separated from land. That deduction is not applied, so built-up
values are upper bounds. Listing prices are also asking prices, which usually
exceed transaction prices.

---

## Resulting account, 2022 closing (constant 2020 prices)

| Class | Value (billion USD) | Share | Grade |
|---|---|---|---|
| Built-up & related | 54.62 | 38.4% | E / I |
| Agriculture | 51.29 | 36.1% | A |
| Other | 27.28 | 19.2% | B |
| Forestry | 9.02 | 6.3% | A |
| Environmental functions | 0.06 | 0.04% | B |
| **National total** | **142.27** | | |

By grade: A 42.4%, E/I 38.4%, B 19.2%. Dakar holds 32.81 billion USD of
built-up value on 20,618 ha; Thiès holds 9.87 billion USD on 22,693 ha.

Replacing the earlier agricultural proxy for forestry (5,900 USD/ha) with the
CWON timber value reduces forestry wealth by 58%.

---

## Caveats on the sources

- **Listings are asking prices**, not transaction prices. The Senhectare
  cession records are the exception.
- **Dates differ**: Jiwall 2020, Loger-Dakar 2024–25, Sénégal Immobilier
  observatory August 2026. No temporal harmonisation is applied; all are
  treated as constant 2020 values.
- **Online listings over-represent urban and peri-urban markets**, so the
  interior is thinly covered, hence the grade I default.
