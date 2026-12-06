# INF304 Final Project

## Overview

In teams of three, you **collect your own real-world data** (at least 1,000 rows), then clean, combine, analyse, visualise and model it to answer a real question. You submit a written report with your code and data, and you defend the project in finals week.

| Item | Rule |
| --- | --- |
| Weight | 40 points of the course grade (the project is graded out of 100, then scaled to 40) |
| Team | 3 students; 60 students = 20 groups |
| Topic | One of the 20 problems in this document, one problem per group (or your own idea, approved by the teacher) |
| Data | Collected by you: at least 1,000 rows; at most 20% generated |
| Content | Every topic of weeks 1 to 15: collection, cleaning, wrangling, aggregation, time series, visualisation, modeling, ethics |
| Defence | Finals week: 10 minutes presentation + 5 minutes questions to every member |
| Bonus | +7 points for a real research article (decide by week 12) |

The goal is not a perfect model. The goal is an honest, interesting answer to a real question, based on data that **you** collected.

## The data rule: collect it yourself

Your main dataset must be **collected by your team with code or with your own survey**, using the collection methods from this course. A finished dataset file downloaded from somewhere else is not allowed as the main data.

**Minimum size and generated data**

* At least **1,000 rows** in the final clean main table (after removing duplicates and bad rows).
* At most **20% of the rows may be generated** (simulated or synthetic). Generated rows must be marked in a column is\_generated and explained in the report.
* Plus **at least one second source** that you combine with the main data (merge or concat): another website, another API, an official table, or your own survey.

**Allowed collection methods (choose at least two)**

| Method | Course week | Example |
| --- | --- | --- |
| Web API (JSON or CSV) | 5 | requests.get(url, params=...) + pd.json\_normalize |
| Web scraping | 5 | requests + BeautifulSoup, or pd.read\_html |
| Repeated collection over time | 5, 11 | the same script every day for 2 to 3 weeks (prices, rates, queues) |
| Your own survey or daily diary | 5, 6 | Google Forms, exported to CSV, with consent |
| Database | 5 | store what you collect in SQLite and read it with SQL |
| Files from official sources | 5 | only as the second source, for example population by city |

**Not allowed as the main data**

* Ready datasets from Kaggle, UCI, GitHub, Hugging Face, data.world or similar.
* Data used in our lectures, practices or assignments: ds\_salaries, MovieLens, the World Bank Kazakhstan indicators, Olympic results, USD/KZT exchange rates from Yahoo, the World Happiness Report, the Microsoft AI applicability scores, the Frey and Osborne automation data, the USGS earthquakes, the Amazon and Google stock prices.
* Tables copied by hand from a report or an article, or generated with an AI chatbot.

**Prove it:** submit the collection scripts and the **raw data as collected**, before cleaning. The teacher may ask you to run a part of the collection live at the defence.

## What your project must include

Every item below must appear in your notebook and be explained in the report. Use it as your checklist.

| Weeks | Topic | Minimum requirement |
| --- | --- | --- |
| 1 to 4 | Python, NumPy, pandas basics | Clean, commented code; functions for repeated steps; NumPy for at least one calculation |
| 5 | Data loading and collection | At least two collection methods; the raw data saved; a data dictionary (every column: meaning, type, unit, source) |
| 6 to 7 | Data cleaning and preparation | Types, missing values, duplicates, text cleaning (string methods or regex), outliers, units; a table of what you changed and how many rows were affected |
| 8 | Data wrangling | At least one merge or concat of two sources; one reshape (pivot, melt, stack or unstack) |
| 9 | Plotting and visualisation | At least 6 charts of different kinds (matplotlib, pandas, seaborn); title, axis labels and units on each; one sentence of finding under each |
| 10 | Aggregation and group operations | groupby with several functions, a pivot table or crosstab, and one transform or apply |
| 11 | Time series | One analysis over time: dates parsed, resample or rolling, a trend or a pattern by hour, day or month |
| 12 | Modeling | A regression or classification model (statsmodels or scikit-learn), train and test split, compared with a simple baseline |
| 13 | Data analysis examples | A clear story: question, data, findings, answer |
| 14 to 15 | Ethics and privacy | How you collected legally and fairly, what personal data you removed, the limits of your data |

**Rule for the time series item:** if your data has no time column, collect it over several days (repeated collection) or include a date in your survey, so that a time analysis is possible.

## Themes and project problems

There are 5 themes with 4 problems each: 20 problems for 20 groups, first come, first served. A problem is a starting point: you sharpen the question in your proposal (that is part of the 10 points for ideation). The sources are suggestions; in week 12 you must show that your source still works and allows collection, and you must name a backup source.

### Theme A. Study and careers

| # | Problem | How to collect | Analysis and model ideas |
| --- | --- | --- | --- |
| A1 | Is a degree worth it? What do employers in Kazakhstan pay for education, experience and English? | Job vacancies from a job site API or scraping (for example hh.kz); + official average salaries by region | Salary by experience and education; share of vacancies that show a salary; regression for salary |
| A2 | Which skills do IT jobs in Kazakhstan ask for, and how often is AI mentioned? | IT vacancies over 3 weeks (API or scraping); skills from the text with regex | Top skills by city and level; AI mentions over time; classify junior vs senior from skills |
| A3 | Sleep, screen time and study: what helps students' marks and mood? | Your own daily diary survey: at least 50 students for 20 days (with consent) | Patterns by weekday; effect of sleep on mood and study hours; regression with person-level controls |
| A4 | What do developers in Kazakhstan build? | GitHub REST API: users with location Kazakhstan, Almaty, Astana and their repositories | Languages by city; growth over years; what predicts stars (age, language, description, size) |

### Theme B. Health and environment

| # | Problem | How to collect | Analysis and model ideas |
| --- | --- | --- | --- |
| B1 | The air we breathe: when and why is Almaty's air worst? | Hourly air-quality and weather API (for example Open-Meteo, no key needed) for 2 to 3 years, + heating season dates | Daily and weekly cycles; winter vs summer; wind and temperature effects; model PM2.5 from weather |
| B2 | Same medicine, different price: how much do pharmacy prices vary? | Scrape 150+ common medicines from 3+ online pharmacies, daily for 2 weeks | Price spread by product and pharmacy; brand vs generic; price changes over time |
| B3 | How healthy is our supermarket? | Product pages of online supermarkets (nutrition, price) + the Open Food Facts API | Sugar and salt by category; are healthy products more expensive per 100 g? Classify "high sugar" |
| B4 | Steps, sleep and mood | Phone or watch exports of steps and sleep + a daily mood survey, 40+ people for 4 weeks (consent, anonymous IDs) | Weekday patterns; correlation of activity and mood; regression; privacy handling is part of the grade |

### Theme C. City and mobility

| # | Problem | How to collect | Analysis and model ideas |
| --- | --- | --- | --- |
| C1 | Student housing: what can a student afford near the universities? | Rent listings (scraping, for example krisha.kz) + university locations; distance with NumPy | Rent by district and distance to campus; price per m²; regression for rent |
| C2 | Where should a new coffee shop open? | OpenStreetMap Overpass API: cafes, universities, offices, bus stops in Almaty + map ratings if available | Density of cafes vs students per district; find gaps; a simple score model |
| C3 | When should you buy a plane ticket from Almaty? | Flight price API or scraping for 10 routes, collected daily for 3 weeks | Price vs days before departure; weekday effects; route comparison; model for price |
| C4 | Used cars: which cars lose value fastest? | Car listings (scraping, for example kolesa.kz): brand, year, mileage, price | Depreciation curves by brand; mileage effect; regression for price |

### Theme D. Money and prices

| # | Problem | How to collect | Analysis and model ideas |
| --- | --- | --- | --- |
| D1 | Our own inflation tracker: how fast do grocery prices change? | 200+ products from 2 to 3 online grocery stores, collected every day for 3 weeks | Daily price index; which categories rise; differences between stores; promotions |
| D2 | Exchange offices vs the National Bank: who wins? | Official rates (National Bank of Kazakhstan) + exchange-office rates by scraping, several times a day for 3 weeks | Buy-sell spreads by city and time of day; how fast offices follow the official rate |
| D3 | Same phone, different price | Smartphones and laptops from 3+ online shops and marketplaces | Price differences for the same model; specs vs price; regression for price |
| D4 | Buy or rent? The price-to-rent ratio of apartments | Sale and rent listings for the same districts (scraping) | Years of rent to buy a flat, by district and size; map-style plot; regression |

### Theme E. Digital life, media and AI

| # | Problem | How to collect | Analysis and model ideas |
| --- | --- | --- | --- |
| E1 | What makes a YouTube video popular in Kazakhstan? | YouTube Data API (free key): videos of 50+ Kazakh channels | Views by length, language (Kazakh or Russian), upload hour; model for views |
| E2 | What do Kazakh news sites write about? | Headlines from 3+ news sites (RSS or scraping), daily for 3 weeks | Topics and words over time; differences between sites; simple sentiment with a word list |
| E3 | What do users love and hate in Kazakh apps? | App store reviews of banking, delivery and taxi apps (for example with google-play-scraper) | Rating over time; complaint words; classify a review as positive or negative |
| E4 | What goes viral on Telegram? | Posts of 20+ public Telegram channels (Telethon API): views, reactions, time | Best hours and days; length, media and topic effects; model for views |

**Your own idea** is welcome if it meets the same rules: collected data, at least 1,000 rows, a real question. It must be approved by the teacher in week 11.

## Timeline and deliverables

![project timeline · week 10 to finals](data:image/png;base64...)

project timeline · week 10 to finals

Projects that collect data every day (prices, rates, diaries) must start in week 12 to reach 1,000 rows in time.

| When | Deliverable | Checked by the teacher |
| --- | --- | --- |
| Week 10 | Teams of 3 registered | Team list |
| Week 11 | Proposal (1 page): problem, question, sources, collection plan, expected rows | Topic approved, counts toward ideation |
| Week 12 | Pilot: 50+ rows collected with your script; backup source; research article decision | Short check in practice |
| Week 13 | 500+ rows collected | Progress check |
| Week 14 | 1,000+ rows, raw and clean; data dictionary | Data checkpoint |
| Week 15 | Analysis, charts and model; draft report | Consultation |
| Finals week | Final submission 48 hours before your defence; defence | Graded |

## Report and presentation

**Final submission (one ZIP or one GitHub repository per group)**

* report.pdf: 10 to 15 pages plus appendix
* collection/: the collection scripts
* data/raw/ and data/clean/: the raw data as collected and the clean data
* analysis.ipynb: runs from top to bottom without errors
* slides.pdf: the defence slides

**Report structure**

1. Title, team members, and a 150-word summary
2. Problem: the question, why it matters, who would use the answer
3. Data collection: sources, methods, dates, number of rows, what you could not collect, and why
4. Data cleaning and wrangling: every step, with the number of rows affected
5. Analysis and visualisation: at least 6 charts, each with its finding
6. Model: target, features, train and test, result compared with a baseline
7. Ethics and limitations: legal collection, privacy, bias, what the data cannot tell
8. Conclusion: the answer to your question, and recommendations
9. Contribution table: who did what, signed by all three members
10. References; appendix with the data dictionary

**Defence (finals week)**

* 10 minutes presentation: every member presents a part.
* 5 minutes questions: the teacher asks **each member** about any part of the project, including code. Every member must understand the whole project.
* The teacher may ask you to run the collection script or a notebook cell live.

## Grading

The project is graded out of 100 points and scaled to the 40 points of the course grade (course points = project points × 0.4). The research article bonus (+7) is added on top.

| Part | Points | Full points when |
| --- | --- | --- |
| Ideation | 10 | The question is original, clear and useful; someone would act on the answer; the scope fits 3 students and the time |
| Data collection | 20 | At least 1,000 clean rows; at least two methods; a second source combined; at most 20% generated and marked; scripts and raw data submitted; a data dictionary |
| Cleaning and wrangling | 15 | Every problem found and fixed, with row counts; merge or concat; a reshape |
| Analysis | 15 | groupby, pivot or crosstab, transform or apply, a time analysis; numbers that answer the question |
| Visualisation | 10 | At least 6 different, honest charts with titles, labels, units and a finding each |
| Model | 10 | A fitting regression or classification model, train and test, a baseline, an honest interpretation |
| Ethics and limitations | 5 | Legal and polite collection, personal data removed, consent where needed, limits stated |
| Report | 5 | The structure above, clear writing, references, contribution table |
| Defence | 10 | Clear presentation in time; every member answers questions about any part |
| **Total** | **100** |  |

**Individual grades:** all members normally get the group grade. If the contribution table and the defence show that a member did clearly less or cannot explain the work, that member's grade is lowered.

**Penalties:** a ready dataset or data from our course used as the main data gives 0 for data collection. Fewer than 1,000 rows or more than 20% generated data costs points in data collection. Late submission follows the syllabus policy.

## Ethics, legal collection and integrity

**Collect legally and politely**

* Read the website's terms of use and robots.txt before scraping. If a site forbids automatic collection, use its official API or choose another source.
* Wait at least 1 second between requests, identify your script with a clear User-Agent, and never try to get around a login, a captcha or a block.
* Use API keys only from your own free accounts; never share them in the report or on GitHub.

**Protect people in your data**

* Do not collect names, phone numbers, emails, ID numbers or exact addresses unless you really need them; if you do, remove them before the analysis.
* Surveys and diaries: explain the purpose, ask for consent, let people skip questions, use codes instead of names, and keep the raw answers private.
* Public posts and reviews are about people too: publish counts and patterns, not quotes that identify a person.
* Kazakhstan's personal data law (No. 94-V) requires consent for collecting and processing personal data, with some exceptions.

**Academic integrity**

* All code and text must be your own team's work. Copying another group's data or code means 0 for the project for both groups.
* You may use AI tools for help with code and language, but you must say where and how in the report. Data, results and references made up by AI are cheating.
* Generated (synthetic) rows above the 20% limit, or hidden in the data, count as fabricated data.
