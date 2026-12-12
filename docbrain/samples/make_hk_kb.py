"""Builds the 'Hari Krishna Exports' company knowledge base (public information only) and uploads it to a running DocBrain.

    python samples/make_hk_kb.py            # write files to samples/hk_knowledge_base/
    python samples/make_hk_kb.py --upload   # ...and upload them into a 'Hari Krishna Exports' folder in the app
Facts come from public sources listed in 07_sources.md. Where sources disagree the files say so; nothing is invented.
"""
import csv, json, os, sys

import docx, openpyxl

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hk_knowledge_base")
FOLDER = "Hari Krishna Exports"

PROFILE = """# Hari Krishna Exports (HK) - Company Profile

**Hari Krishna Exports Private Limited** (also written *Harikrishna Exports*, brand name **HK**) is an Indian diamond manufacturing
and exporting company. It cuts and polishes diamonds in Surat, Gujarat, and exports polished diamonds around the world.

## At a glance
| Item | Detail |
|---|---|
| Legal name | Hari Krishna Exports Private Limited |
| Short name | HK |
| Founded | 1992, in Surat, Gujarat, India |
| Founders | Savji Dholakia with his brothers Himmat, Tulsi and Ghanshyam Dholakia |
| Chairman | Savji Dholakia (Padma Shri, 2022) |
| Business | Diamond manufacturing (cutting and polishing) and export; own jewellery brand KISNA |
| Headquarters | Mumbai (Bandra Kurla Complex) |
| Manufacturing | Surat, Gujarat |
| Jewellery brand | KISNA, launched 2005 |
| Export reach | 79 countries per Wikipedia; a company press release says "over 107 countries" (sources differ) |
| Other presence | One report mentions Belgium, Hong Kong and England besides India |
| Website | hk.co |

## What the company does
1. **Diamond manufacturing:** rough diamonds are cut and polished into finished stones in Surat.
2. **Export:** polished diamonds are sold to customers in dozens of countries.
3. **Jewellery retail brand:** KISNA sells diamond jewellery through a large network of retail outlets across India.
4. **Social responsibility:** CSR through the Dholakia Foundation and company programmes (see 05_csr_sustainability_awards.md).

## Why it is well known
- It is among India's largest diamond manufacturers and exporters.
- It became widely reported for lavish Diwali gifts to employees (cars, flats and jewellery), see 04_employees_and_culture.md.
- Its jewellery brand KISNA is described as India's largest diamond jewellery brand by number of outlets.
"""

HISTORY = """# Hari Krishna Exports - History and Timeline

## Origins
Savji Dholakia was born in a farming family in **Dudhala, Amreli district, Gujarat**. He studied only up to the 4th standard and left
school at about age 13. He entered the diamond trade through his paternal uncle's diamond business in **Surat**; his brothers Himmat and
Tulsi joined later.

## Timeline
| Year | Event |
|---|---|
| 1992 | Savji Dholakia and brothers Himmat, Tulsi and Ghanshyam found Hari Krishna Exports Private Limited in Surat |
| 2005 | The company launches its jewellery brand **KISNA** |
| 2014 | Widely reported Diwali gifts to staff: 491 cars, 525 pieces of diamond jewellery and 200 apartments (about Rs 50 crore, as reported) |
| 2017 | A Times of India report alleges Employees' Provident Fund evasion of about Rs 16.66 crore (as noted on Wikipedia) |
| 2018 | Three employees completing 25 years are gifted Mercedes-Benz GLS SUVs, each reported at about Rs 1 crore |
| 2022 | Savji Dholakia receives the Padma Shri; the Dholakia Foundation wins TERI's Water Sustainability Award (2022-23) |
| 2023 | Dun & Bradstreet presents HK with an ESG Leadership Award |
| 2024 | Named "Most Socially Responsible Company (CSR)" at IGJA 2024; Jewellery World Awards jury special recognition for environmental stewardship |
| 2025 | Wins the Jewellery World Awards (JWA) Hong Kong 2025 Environmental Stewardship award |

Note: some sources give different numbers for the same event (see 06_faq_and_known_gaps.md).
"""

LEADERS = """# Leadership and Founders

## Savji Dholakia - Founder and Chairman
- Born in a farming family in Dudhala, Amreli district, Gujarat.
- Left school after 4th standard at about 13 and joined his uncle's diamond business in Surat.
- Co-founded Hari Krishna Exports in 1992 with his brothers.
- Received the **Padma Shri in 2022**.
- Publicly known for rewarding long-serving employees with cars, flats and jewellery, and for philanthropy.

## The founding brothers
| Name | Role |
|---|---|
| Savji Dholakia | Founder and Chairman |
| Himmat Dholakia | Co-founder |
| Tulsi Dholakia | Co-founder |
| Ghanshyam Dholakia | Co-founder and Managing Director (as described in a 2008 interview) |

The company website has a page on the group's leaders (hk.co/hari-krishna-group-leaders). Titles of other executives are not
recorded in this knowledge base.
"""

PRODUCTS = """# Products, Brands and Markets

## Diamonds (core business)
- Cut and polished diamonds manufactured in Surat, Gujarat.
- Exported worldwide. Reported reach: 79 countries (Wikipedia) or over 107 countries (company press release).
- The company states a commitment to **conflict-free, responsibly sourced** diamonds.

## KISNA (jewellery brand)
- Launched in **2005** by Hari Krishna Exports.
- Described as **India's largest diamond jewellery brand** by distribution.
- Reported network: **over 6,250 outlets** across India.
- Sold through retail partners; KISNA also runs CSR activities such as the Kisna Diamond Marathon.

## Locations
| Place | Role |
|---|---|
| Surat, Gujarat | Manufacturing units and the original base |
| Mumbai (BKC) | Headquarters |
| Belgium, Hong Kong, England | Presence mentioned in one report (not independently confirmed here) |

Lab-grown diamond production is not covered by the sources used for this knowledge base.
"""

EMPLOYEES = """# Employee Details (public information only)

Everything here comes from public press coverage and the public Wikipedia page. Numbers differ between outlets and years, so each row names its source and year. Individual employee records, salaries and the internal organisation chart are **not public** and are not part of this knowledge base.

## Headcount over time
| Year | Reported employees | Source |
|---|---|---|
| 2014 | about 6,000 (another version of the same coverage says 9,000) | Press coverage of the 2014 Diwali gifts |
| 2016 | about 5,500 | AFP-based reports on the 2016 Diwali gifts |
| 2018 | about 6,000 | Older copy of the Wikipedia page |
| 2023 | about 8,000 | Wikipedia |

Use the latest figure (about 8,000) for "how many people work at Hari Krishna", and say it is approximate. The exact current count is not published.

## Where employees work
- Manufacturing (cutting and polishing diamonds): Surat, Gujarat. This is where most of the workforce is.
- Headquarters: Mumbai (BKC).
- Overseas offices reported in the press: Belgium, Hong Kong and England.

## Who is rewarded
Rewards were framed as recognition of performance and loyalty, and they included staff at every level, cleaning staff among them (2014 coverage).

| Year | What was reported | Notes |
|---|---|---|
| 2014 | 491 cars, 525 pieces of diamond jewellery and 200 apartments, about Rs 50 crore in total | Other outlets cite 1,268 employees receiving about Rs 4 lakh each toward a car, flat or jewellery. Counts differ by source. |
| 2016 | About 1,260 cars and 400 flats, about Rs 51 crore, in addition to the normal Diwali bonus | Times of India report, repeated by Fortune, Scroll and others |
| 2018 | 3 employees with 25 years of service each received a Mercedes-Benz GLS SUV, about Rs 1 crore each | Business Today |

## In the founder's words
Savji Dholakia said the aim is for employees to grow in their personal lives: to own a house, a car or jewellery in return for their contribution to the company's growth.

## Reported criticism (allegations, not confirmed here)
- A news portal disputed the gifts, saying employees are paid on a cost-to-company basis and the gifts may be funded from amounts deducted from salary under the bonus heading.
- A January 2017 Times of India report alleged EPF evasion of about Rs 16.66 crore.

## What is not public
- Individual employee names, salaries, attendance and HR policies.
- The current exact headcount and the headcount by city or department.

## Sources
Wikipedia (Hari Krishna Exports), Business Today (2018), Fortune (2016), Scroll, Outlook India, Business Standard (2014), Deccan Chronicle (2014), Times of India (2016 and 2017 reports as quoted by others). See 07_sources.md for links.
"""

PEOPLE = """# Employees and Culture

## Scale
Reported headcount differs by source and year: about **6,000-6,500** in some reports, and **9,000** in another version of the 2014
coverage. Treat the figure as approximate.

## Diwali bonuses and loyalty gifts
Hari Krishna became internationally known for gifting employees.
- **2014:** reported 491 cars, 525 pieces of diamond jewellery and 200 apartments, about Rs 50 crore in total. Other reports cite
  slightly different counts (for example 424 cars and 207 flats in one article).
- **2018:** three employees who completed 25 years received **Mercedes-Benz GLS SUVs**, each worth about Rs 1 crore.
- Gifts were described as rewards for performance and loyalty.

## Criticism and disputes (reported)
- A news portal (Mera News) disputed the gifts, saying employees are paid on a cost-to-company basis and that the gifts may be
  funded from amounts deducted from salary under the bonus heading, per Wikipedia.
- A January 2017 Times of India report alleged EPF evasion of about **Rs 16.66 crore**.
These are allegations as reported by the press; this knowledge base does not confirm or deny them.

## Culture themes
Founder-led, long-tenure rewards, philanthropy and a focus on sustainability and community work.

Internal HR policies of the company are **not** part of this public knowledge base.
"""

CSR = """# CSR, Sustainability and Awards

## CSR and sustainability
- **Dholakia Foundation** is the philanthropic arm; it won the **TERI Water Sustainability Award 2022-23** in the category
  "Protect and Restore Community Water Resources".
- **Kisna Diamond Marathon:** a charity run whose proceeds support the **Swachh Bharat Abhiyan**.
- Responsible sourcing of **conflict-free** diamonds.
- Tree plantation and water-body rejuvenation programmes.

## Awards
| Year | Award | Body |
|---|---|---|
| 2025 | Environmental Stewardship award | Jewellery World Awards (JWA), Hong Kong |
| 2024 | Jury's Special Recognition for Environmental Stewardship | Jewellery World Awards |
| 2024 | Most Socially Responsible Company (CSR) | IGJA 2024 |
| 2023 | ESG Leadership Award | Dun & Bradstreet |
| 2022-23 | Water Sustainability Award (Dholakia Foundation) | TERI |
| Ongoing | 23rd honour from GJEPC; reported 22 consecutive awards over 18 years | GJEPC |
| 2022 | Padma Shri to chairman Savji Dholakia | Government of India |
"""

CUSTOMERS = """# Customers, Clients and Markets (public information)

## Who are HK's customers?
Hari Krishna Exports sells **polished diamonds and diamond jewellery to businesses (B2B)**, not to individual shoppers. Public company material says its customers are:
- **Jewellers and jewellery brands** - HK describes itself as trusted by leading jewellers and brands worldwide.
- **Retail chains** - a company blog (2022) says most production is exported to international markets, including several retail chains in the USA, Europe, the Far East and Australia.
- **Wholesale buyers** - HK runs wholesale loose-diamond pages for several markets, including the United States.
- **Indian consumers, through its own retail brand** - **KISNA**, the diamond jewellery brand launched in 2005, sells through more than 6,250 outlets in India.

## Which markets does HK serve?
HK states a strong presence in the **USA, Hong Kong, the UK, Israel, Belgium and the UAE**, and also serves Europe, the Far East, Australia and the rest of Asia.
Reach is quoted differently by different sources: 79 countries (Wikipedia, likely out of date), 107+ countries and 110 countries (company pages) and 108 countries (a 2025 company press release).

## Distribution
A 2025 company news release names **Mukesh Dholakia** as head of **H.K. Impex, HK's distributor in Hong Kong**. It is the only named distribution partner found in public sources.

## Important: HK does not publish a named client list
**HK does not publicly list the names of individual customers.** Public sources describe customer *types* and *markets* only. If someone asks "Who are HK's clients?", the honest answer is:
HK supplies jewellers, jewellery brands and retail chains in markets such as the USA, Hong Kong, the UK, Europe, Israel, Belgium, the UAE, Australia and the Far East, and sells to Indian consumers through its KISNA retail brand - but it does not name specific client companies publicly.

## Do not confuse HK with similarly named companies
Several unrelated firms have almost the same name. This knowledge base is only about **Hari Krishna Exports Pvt. Ltd., the diamond manufacturer (brand HK, KISNA)**. Others include Shree Hari Krishna Export (listed as a spices, tobacco and makhana exporter), Hari Krishna Trading Co. (Surat) and Hare Krishna Impex (Surat). Common spellings of the diamond company: *Hari Krishna*, *Harikrishna*, *HK*; "Hare Krishna" is usually a different business.
"""

FINANCE = """# Turnover History and India Presence (public information)

## Turnover (revenue) over the years
HK is privately held and does not publish audited accounts on its website, so figures come from interviews, press and company-filing aggregators. **They disagree, so each is attributed:**

| Period | Reported turnover | Source and caveat |
|---|---|---|
| FY 2007-08 (early years) | About **Rs 1,025 crore**, up 49% on the year before | Ghanshyam Dholakia, founder and MD, in a 2008 YourStory interview |
| FY 2013-14 | About **USD 650 million (roughly Rs 4,000 crore)**, up 104% on the previous year | Company-style profile; unverified |
| FY 2023-24 | **Rs 5,712.7 crore**, down about 36% on the year before | Tofler (based on company filings) |
| 2023 (magazine) | About **USD 1.5 billion** a year | Rapaport magazine feature |
| No year given | Rs 16,000 crore (US$2.1 billion); an older copy of the same page says Rs 7,000 crore | Wikipedia infobox, no year and no filing cited |

**Short answer to "what was the early turnover?":** about **Rs 1,025 crore in FY 2007-08**, growing to roughly Rs 4,000 crore by 2014, according to the founder and a company profile.
**Short answer to "what is the recent turnover?":** the filing-based figure is about **Rs 5,700 crore for FY 2023-24**; larger figures in circulation are unverified.
Savji Dholakia's personal net worth is reported at around Rs 12,000 crore (a DNA India report; not verified).

## India presence (KISNA retail brand and sales)
HK sells to Indian consumers through **KISNA**, its diamond and gold jewellery brand. HK does **not publish an official count of Indian states**. Press reports of KISNA store openings place stores in at least **14 states and union territories** (counted here from the places named in those reports; this is not a company statement):
Uttar Pradesh (Ayodhya, Bareilly, Lucknow, Prayagraj, Ghaziabad, Fatehpur, Etawah, Lalitpur, Budaun), Delhi, Maharashtra (Mumbai), Karnataka (Bangalore), Telangana (Hyderabad), West Bengal (Siliguri, Burdwan), Haryana (Hisar), Chhattisgarh (Raipur, Ambikapur), Jammu and Kashmir (Jammu), Punjab (Jalandhar), Uttarakhand (Dehradun), Odisha (Cuttack, Berhampur), Bihar (Jehanabad) and Jharkhand (Deoghar, its first exclusive store there).

**Store counts differ by date and by definition:**
- A 2025 report: **64 exclusive showrooms and about 3,000 shop-in-shop outlets** across India.
- Earlier reports: **3,500+ outlets** in total, or **150 exclusive outlets in 100+ cities** (target 200) plus 1,500+ shop-in-shop points. Counts that include shop-in-shop and retailer touchpoints are much larger than the number of KISNA-owned or franchised showrooms.
- 2025 plan: **60+ new showrooms**, including Hyderabad, Kolkata, Chennai, Guwahati, Vizag, Rajkot, Meerut, Faridabad, Bhubaneswar and the states of Assam and Manipur.
"""

COUNTRIES = """# Countries, Export Markets and Country-wise Revenue (public information)

## Short answer
**HK does not publish revenue or sales broken down by country, and no reliable public country-wise split was found.** Any percentage per country you may see elsewhere is not from the company. What is public is the *number* of countries, the *regions* it sells to, and where its offices are.

## How many countries does HK sell to? (sources differ by date)
| Claim | Source |
|---|---|
| Polished diamonds to **79 countries** | Wikipedia (older figure); a company-profile site also says "over 79 countries, including the US, Europe and the UAE" |
| **More than 86 countries** | Founder family site (savjidholakia.com) |
| **Over 107-108 countries** | The company's own 2025 press material (the most recent figure) |

## Which markets are named
- Customers named by type and region: jewellers, jewellery brands and retail chains in the **USA, Hong Kong, the UK, Europe, Israel, Belgium, the UAE, Australia and the Far East**, plus Indian consumers through the KISNA brand.
- **Offices** (locations, not sales): Surat (manufacturing), Mumbai (headquarters, BKC), Dubai, New York, Hong Kong and Antwerp.

## Industry context (all of India's polished-diamond exports, NOT HK's own numbers)
- India's cut and polished diamond exports were about **USD 13.3 billion in FY 2024-25, down about 16.8%** (GJEPC, as reported by Reuters/Kitco, April 2025), a roughly two-decade low.
- The **USA took about 37%** of India's polished-diamond exports in FY25 (GJEPC half-yearly report, H1 FY2025-26). Direct US exports then fell sharply in April-August 2025.
- **Hong Kong, the UAE and the USA** are the main destinations; ICRA notes the US and China (via Hong Kong) remain the primary end markets. Exact FY25 shares for Hong Kong, the UAE and Belgium were not readable in the sources found.
- Do not read these as HK's own split: HK is one of many exporters, and its mix may differ.

## Where an exact country-wise split could come from
GJEPC country-wise export statistics (industry level), India customs/export data for HK's shipments (paid sources), or HK's own disclosures if it ever publishes them.
"""

FACTS = """# Facts and Figures: Scale, Group Entities and Recognition (public information)

Each figure is attributed; where sources disagree, both are shown. HK is privately held and publishes few official numbers.

## Scale of operations
| Measure | Reported figure | Source and caveat |
|---|---|---|
| Employees | About **8,000** (as of 2023) | Wikipedia |
| Employees (earlier) | About **6,000** (as of 2018) | Older copy of the same Wikipedia page |
| Production | More than **40,000 carats of diamonds a month** (about 500,000 carats a year) | Wikipedia |
| Production (2022 profile) | More than **45,000 carats a month** | Natural Diamonds Council profile, 2022 |
| Countries supplied | **79** (Wikipedia), **81** (2022 profile), **86+** (founder family site), **107-108** (company, 2025) | Counts grow with the date of the source |
| Founded | **1992**, Surat, as a diamond cutting and polishing unit, by Savji Dholakia and his three brothers | Wikipedia, company site |
| Headquarters | Bandra Kurla Complex (BKC), **Mumbai**; manufacturing in **Surat** | Company site |
| Offices | Surat, Mumbai, Dubai, New York, Hong Kong, Antwerp | Company site, press |

Production figures are volumes of diamonds manufactured per month, not counts of stones. Which figure is current is not stated.

## Group entities and brands
- **KISNA**: the retail jewellery brand, started in **2005**.
- **H.K. Designs and Kisna Diamond Jewellery**: two brands established by the group in 2005 (HK Group history).
- **H. K. Jewels Pvt. Ltd.**: named in a 2023 item as the parent company of Kisna Diamond & Gold Jewellery.
- **Imperial Jewels**: the research and development unit set up in **2014** in Mumbai.
- **Wholesale diamonds**: the original and largest business (natural polished diamonds sold to jewellers and brands worldwide).

## Awards and recognition
- **Padma Shri 2022** to founder-chairman **Savji Dholakia** for social work, presented at Rashtrapati Bhavan by President Ram Nath Kovind.
- **IGJA 2024: "Most Socially Responsible Company (CSR)"**, which the company describes as its **23rd GJEPC honour**, after 22 consecutive awards over 18 continuous years.
- **GJEPC "Most Innovative Company of the Year" 2012-13** and **JNA "Outstanding Enterprise of the Year" 2014** (Wikipedia).
- **JWA Sustainability Award 2025** (jury's special recognition for environmental stewardship).
- **TERI Water Sustainability Award**, category "Protect and Restore Community Water Resources" (Dholakia Foundation work).
- **Dholakia Foundation** won a philanthropy award at the Indian Family Business Awards 2022; Savji Dholakia received the Informa Markets Jewellery **"Extraordinary 40"** award.

## Giving back
The **Dholakia Foundation** (set up in 1996 as the Hari Krishna Charitable Trust) is the group's philanthropic arm. One source credits Savji Dholakia with creating about **75 lakes** for water conservation (single-source claim).

## Not found in public sources
Number of factories, a launch year for any "HK Diamonds" brand, any lab-grown diamond subsidiary, and details of a "Sarthak Mission" or Narmada donation.
"""

SOURCES = """# Sources

This knowledge base uses public information only.
- Wikipedia: Hari Krishna Exports - https://en.wikipedia.org/wiki/Hari_Krishna_Exports
- Wikipedia: Savji Dholakia - https://en.wikipedia.org/wiki/Savji_Dholakia
- Rapaport: Commerce and Conscience, The Hari Krishna Story - https://rapaport.com/magazine-article/commerce-and-conscience-the-hari-krishna-story/
- HK blog: HK's journey of excellence - https://www.hk.co/blog/?p=1583
- HK leaders page - https://hk.co/hari-krishna-group-leaders
- HK sustainability - https://hk.co/sustainability
- HK news: IGJA 2024 CSR award - https://www.hk.co/blog/news/hari-krishna-exports-csr-award-igja-2024/
- HK news: JWA Hong Kong 2025 - https://www.hk.co/blog/news/hari-krishna-exports-award-jwa-hong-kong-2025/
- Business Today (2018 Mercedes gift) - https://businesstoday.in/latest/corporate/story/surat-diamond-trader-savji-dholakia-gifts-mercedes-to-employees-109989-2018-09-28
- Fortune (2016 Diwali gifts) - https://fortune.com/2016/10/28/india-boss-diwali-houses-jewelry-cars
- YourStory interview with Ghanshyam Dholakia - https://yourstory.com/2008/10/ghanshyam-dholakia-founder-and-md-harikrishna-exports
- YourStory 2008: Ghanshyam Dholakia interview (FY2007-08 turnover) - https://yourstory.com/2008/10/ghanshyam-dholakia-founder-and-md-harikrishna-exports
- Tofler: Hari Krishna Exports Pvt Ltd (filing-based revenue) - https://www.tofler.in/hari-krishna-exports-private-limited/company/U36912MH2012PTC227014
- Retail Insight Network: KISNA - https://www.retail-insight-network.com/news/kisna-diamond-gold-jewellery
- Franchise India: KISNA 150 EBO milestone - https://www.franchiseindia.com/index.php/insights/en/news/kisna-hits-150-ebo-milestone-eyes-200-by-diwali.58772
- DNA India: Savji Dholakia net worth report - https://www.dnaindia.com/business/report-surat-s-richest-man-savji-dhanji-dholakia-son-worked-at-bakery-12000crore-net-worth-diamond-trade-hub-3069419
- Kitco/Reuters: India's polished diamond exports hit two-decade low (Apr 2025) - https://www.kitco.com/news/off-the-wire/2025-04-14/indias-polished-diamond-exports-hit-two-decade-low-industry-group-says
- GJEPC Gem & Jewellery Half Yearly Report H1 FY2025 - https://www.gjepc.org/pdf/Gem-&-Jewellery-Half-Yearly-Report-H1-FY2025-Final.pdf
- Savji Dholakia family site (HK group, 86+ countries) - https://savjidholakia.com/hk-group/
- Company-profile listing (79 countries) - https://ghost.bitscale.ai/hari-krishna-exports-pvt-ltd
- Wikipedia: Hari Krishna Exports (employees, production, awards) - https://en.wikipedia.org/wiki/Hari_Krishna_Exports
- Natural Diamonds Council: Hari Krishna Group - For a Better Tomorrow (2022) - https://www.naturaldiamonds.com/ae/industry-insights-ae/diamond-industry-ae/hari-krishna-group-for-a-better-tomorrow
- HK achievements - https://hk.co/hk-achievements
- HK: IGJA 2024 CSR award - https://www.hk.co/blog/news/hari-krishna-exports-csr-award-igja-2024/
- HK: Padma Shri 2022 - https://www.hk.co/blog/news/diamantaire-savjibhai-dholakia-honoured-with-padma-shri-award-2022/
- GJEPC Solitaire: Dholakia Foundation philanthropy award 2022 - https://gjepc.org/solitaire/?p=22575
- HK wholesale diamonds page (markets and customer types) - https://hk.co/WholesaleDiamonds
- HK business entities - https://hk.co/services
- HK blog: diamond manufacturer in the US - https://www.hk.co/blog/?p=1834
- GJEPC Solitaire: Commitment towards society's welfare - https://gjepc.org/solitaire/commitment-towards-societys-welfare/

Information was gathered in December 2026 and may be out of date. Verify with the company before relying on it.
"""

FAQ = [
    ("What is Hari Krishna Exports?", "An Indian diamond manufacturing and exporting company based in Surat, Gujarat, with headquarters in Mumbai."),
    ("When was Hari Krishna Exports founded and by whom?", "In 1992 in Surat by Savji Dholakia with his brothers Himmat, Tulsi and Ghanshyam Dholakia."),
    ("Who is the chairman?", "Savji Dholakia, who received the Padma Shri in 2022."),
    ("Where is the headquarters?", "Mumbai (Bandra Kurla Complex). Manufacturing units are in Surat."),
    ("What is KISNA?", "HK's diamond jewellery brand, launched in 2005, described as India's largest with over 6,250 outlets."),
    ("How many countries does HK export to?", "Sources differ: 79 countries (Wikipedia) or over 107 countries (a company press release)."),
    ("How many employees does HK have?", "Reported figures vary, about 6,000-6,500 in some reports and 9,000 in another; treat as approximate."),
    ("What is HK's revenue country-wise?", "HK does not publish revenue by country and no reliable public split exists. It claims sales to 79 (older), 86+ and over 107-108 (2025) countries; named markets are the USA, Hong Kong, the UK, Europe, Israel, Belgium, the UAE, Australia and the Far East. See 03e_countries_and_exports.md."),
    ("How many people work at HK and how much does it produce?", "About 8,000 employees (2023; 6,000 in 2018) and more than 40,000 carats of diamonds a month (45,000+ in a 2022 profile). See 03f_facts_and_figures.md."),
    ("What awards has HK won?", "Padma Shri 2022 to Savji Dholakia; IGJA 2024 Most Socially Responsible Company (its 23rd GJEPC honour); GJEPC Most Innovative Company 2012-13; JNA Outstanding Enterprise 2014; JWA Sustainability Award 2025; TERI Water Sustainability Award."),
    ("What is HK's turnover?", "Sources differ. About Rs 1,025 crore in FY2007-08 (founder interview), roughly USD 650 million (about Rs 4,000 crore) in 2014, Rs 5,712.7 crore for FY2023-24 per Tofler filings, and about USD 1.5 billion per Rapaport (2023). Larger numbers are unverified."),
    ("In how many Indian states does HK operate?", "HK does not publish a count. Press reports of KISNA stores name at least 14 states and union territories (UP, Delhi, Maharashtra, Karnataka, Telangana, West Bengal, Haryana, Chhattisgarh, J&K, Punjab, Uttarakhand, Odisha, Bihar, Jharkhand)."),
    ("Who are HK's clients or customers?", "HK sells to jewellers, jewellery brands and retail chains in the USA, Hong Kong, the UK, Europe, Israel, Belgium, the UAE, Australia and the Far East, and to Indian consumers via KISNA. It does not publish a list of named client companies."),
    ("Is Hare Krishna Industry the same as Hari Krishna Exports?", "Probably not. 'Hare Krishna' businesses are often unrelated. This knowledge base covers Hari Krishna Exports (HK), the Surat diamond manufacturer."),
    ("What are HK's famous Diwali gifts?", "In 2014 it was reported to gift 491 cars, 525 pieces of jewellery and 200 apartments; in 2018 three 25-year employees got Mercedes GLS SUVs."),
    ("What is the Dholakia Foundation?", "HK's philanthropic arm; it won the TERI Water Sustainability Award 2022-23."),
    ("What awards has HK won recently?", "JWA Hong Kong 2025 Environmental Stewardship, IGJA 2024 Most Socially Responsible Company, D&B ESG Leadership Award 2023."),
    ("Does HK use conflict-free diamonds?", "The company states a commitment to conflict-free, responsibly sourced diamonds."),
    ("What controversies are reported?", "A disputed claim about how the gifts are funded and a 2017 allegation of about Rs 16.66 crore EPF evasion; both are press reports, not confirmed here."),
]

GAPS = """# Known Gaps (what this knowledge base does NOT contain)

If a question is about any of these, the correct answer is that the documents do not say.
- Audited financials and profit. Turnover figures exist but disagree by source (see 03d_turnover_and_india_presence.md); there is no official profit figure.
- Number of factories, a lab-grown subsidiary, and a launch year for 'HK Diamonds' (not in public sources; see 03f_facts_and_figures.md).
- Revenue or sales by country (not published; only country counts and named markets exist, see 03e_countries_and_exports.md).
- An official number of Indian states served (only press-reported KISNA store locations exist).
- Current exact employee count.
- Lab-grown diamond business details and certifications beyond conflict-free sourcing.
- Names of individual customers or client companies (HK publishes customer types and markets, not a client list).
- Names and titles of executives other than the founding brothers.
- Internal HR policies, salaries, hiring process, contact details and internal documents.
- Prices, product catalogue and store list.
- Where figures conflict, both are stated: exports to 79 vs 107+ countries; staff 6,000-6,500 vs 9,000; 491 cars vs 424 cars.
"""


def build():
    os.makedirs(ROOT, exist_ok=True)
    w = lambda n, t: open(os.path.join(ROOT, n), "w", encoding="utf-8").write(t)
    w("01_company_profile.md", PROFILE)
    w("02_history_timeline.md", HISTORY)
    w("03_leadership.md", LEADERS)
    w("03b_products_brands_markets.md", PRODUCTS)
    w("03c_customers_and_markets.md", CUSTOMERS)
    w("03d_turnover_and_india_presence.md", FINANCE)
    w("03e_countries_and_exports.md", COUNTRIES)
    w("03f_facts_and_figures.md", FACTS)
    w("04_employees_and_culture.md", PEOPLE)
    w("04b_employee_details.md", EMPLOYEES)
    w("05_csr_sustainability_awards.md", CSR)
    w("07_sources.md", SOURCES)
    faq_md = "# FAQ and Known Gaps\n\n" + "\n\n".join(f"**Q: {q}**\nA: {a}" for q, a in FAQ) + "\n\n" + GAPS
    w("06_faq_and_known_gaps.md", faq_md)
    json.dump({"company": "Hari Krishna Exports Private Limited", "short_name": "HK", "founded": 1992, "founded_in": "Surat, Gujarat, India",
               "founders": ["Savji Dholakia", "Himmat Dholakia", "Tulsi Dholakia", "Ghanshyam Dholakia"], "chairman": "Savji Dholakia",
               "headquarters": "Mumbai (BKC)", "manufacturing": "Surat", "brand": {"name": "KISNA", "launched": 2005, "outlets": "6,250+"},
               "export_countries": {"wikipedia": 79, "press_release": "107+"}, "website": "hk.co"},
              open(os.path.join(ROOT, "company_facts.json"), "w", encoding="utf-8"), indent=2)
    with open(os.path.join(ROOT, "timeline.csv"), "w", newline="", encoding="utf-8") as f:
        c = csv.writer(f); c.writerow(["year", "event"])
        for r in [(1992, "Founded in Surat by Savji, Himmat, Tulsi and Ghanshyam Dholakia"), (2005, "KISNA jewellery brand launched"),
                  (2014, "Diwali gifts reported: 491 cars, 525 jewellery pieces, 200 flats"), (2017, "EPF evasion allegation reported (Rs 16.66 crore)"),
                  (2018, "Mercedes GLS gifted to three 25-year employees"), (2022, "Padma Shri to Savji Dholakia; TERI water award to Dholakia Foundation"),
                  (2023, "Dun & Bradstreet ESG Leadership Award"), (2024, "IGJA Most Socially Responsible Company; JWA jury recognition"),
                  (2025, "JWA Hong Kong Environmental Stewardship award")]:
            c.writerow(r)
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Awards"; ws.append(["Year", "Award", "Body"])
    for r in [(2025, "Environmental Stewardship", "Jewellery World Awards, Hong Kong"), (2024, "Jury's Special Recognition, Environmental Stewardship", "Jewellery World Awards"),
              (2024, "Most Socially Responsible Company (CSR)", "IGJA"), (2023, "ESG Leadership Award", "Dun & Bradstreet"),
              ("2022-23", "Water Sustainability Award (Dholakia Foundation)", "TERI"), (2022, "Padma Shri (Savji Dholakia)", "Government of India")]:
        ws.append(r)
    m = wb.create_sheet("Key figures"); m.append(["Metric", "Value", "Note"])
    for r in [("Founded", 1992, ""), ("KISNA launched", 2005, ""), ("KISNA outlets", "6,250+", "reported"), ("Export countries", "79 or 107+", "sources differ"),
              ("Employees", "6,000-9,000", "sources differ"), ("2014 Diwali gifts - cars", 491, "reported"), ("2014 Diwali gifts - flats", 200, "reported")]:
        m.append(r)
    wb.save(os.path.join(ROOT, "awards_and_key_figures.xlsx")); wb.close()
    d = docx.Document(); d.add_heading("Hari Krishna Exports - One-page brief", 0)
    for t in ["Hari Krishna Exports (HK) is a Surat-based diamond manufacturer and exporter founded in 1992 by Savji Dholakia and his brothers.",
              "Its jewellery brand KISNA, launched in 2005, is described as India's largest diamond jewellery brand.",
              "HK is known for employee Diwali gifts, CSR through the Dholakia Foundation, and sustainability awards.",
              "Public information only; see 07_sources.md and 06_faq_and_known_gaps.md."]:
        d.add_paragraph(t)
    d.save(os.path.join(ROOT, "company_brief.docx"))
    print("Wrote", len(os.listdir(ROOT)), "files to", ROOT)


def upload():
    import httpx
    api = "http://localhost:8000/api"
    with httpx.Client(timeout=600) as c:
        fid = next((f["id"] for f in c.get(f"{api}/folders").json() if f["name"] == FOLDER and f.get("parent_id") is None), None)
        if fid is None:
            fid = c.post(f"{api}/folders", json={"name": FOLDER, "parent_id": None}).json()["id"]
        have = {d["name"] for d in c.get(f"{api}/documents").json() if d.get("folder_id") == fid}
        for n in sorted(os.listdir(ROOT)):
            if n in have:
                print("skip", n); continue
            with open(os.path.join(ROOT, n), "rb") as fh:
                r = c.post(f"{api}/upload", files={"file": (n, fh)}, data={"folder_id": str(fid)})
            print("OK  " if r.status_code == 200 else f"FAIL {r.status_code}", n)


if __name__ == "__main__":
    build()
    if "--upload" in sys.argv:
        upload()
