"""
CarStats.ie | About page (/about/): what the site is, where the data comes from, how it is
built, who makes it, how to use the figures and how to get in touch.
    python _tools/build_about.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simple_page import render  # noqa: E402

CSS = """
  .ab-wrap { max-width: 900px; }
  .ab-wrap h2 { font-size: 19px; margin: 0 0 10px; color: #e8eaed; }
  .ab-wrap p, .ab-wrap li { font-size: 15px; line-height: 1.65; color: #c9d1d9; }
  .ab-wrap a { color: #4f8cff; }
  .ab-wrap ul { padding-left: 20px; margin: 0 0 6px; }
  .ab-wrap > .cv-card { margin-bottom: 12px; }
"""

BODY = """
<div class="cv-wrap ab-wrap">
  <div class="cv-card wide">
    <h2>What CarStats.ie is</h2>
    <p>CarStats.ie is a free, independent site about Ireland's car market. It shows how many new cars are registered and how many used cars are imported every month, by make, model, engine type and county, along with vans, trucks, buses and every other vehicle type. The aim is simple: make official vehicle statistics easy to read, compare and share.</p>
    <ul>
      <li><a href="/new-cars/">New cars</a>, <a href="/used-imports/">used imports</a> and <a href="/new-vs-used/">new vs used</a></li>
      <li><a href="/electric/">Electric cars</a>, <a href="/models/">car models</a>, <a href="/make/">every make</a> and <a href="/county/">every county</a></li>
      <li><a href="/commercial/">Vans, trucks and buses</a> and <a href="/licensing/">motorcycles, tractors and more</a></li>
      <li><a href="/reports/">Monthly market reports</a> and tools for buyers, such as the <a href="/motor-tax-calculator/">motor tax calculator</a></li>
    </ul>
  </div>

  <div class="cv-card wide">
    <h2>Where the data comes from</h2>
    <p>Registration figures come from SIMI, the Society of the Irish Motor Industry. Figures for vehicles licensed for the first time, every vehicle type and car models by month come from the Central Statistics Office (CSO). The two count slightly different moments, which is explained on <a href="/about-the-data/">about the data</a> and compared on <a href="/registrations-vs-licensing/">registered vs taxed</a>.</p>
    <p>CarStats.ie is not affiliated with SIMI, the CSO or any car brand or dealer.</p>
  </div>

  <div class="cv-card wide">
    <h2>How it is built</h2>
    <p>The site updates itself. Each month an automated pipeline collects the new figures, checks them, stores them in a database and rebuilds every page and chart, usually within days of the data being published. It is built with Python, SQL, BigQuery and GitHub Actions, and the charts are drawn in the browser. You can read more in the <a href="https://yes-analytics.com/case-studies/carstats/" target="_blank" rel="noopener">CarStats.ie case study</a>.</p>
  </div>

  <div class="cv-card wide">
    <h2>Who makes it</h2>
    <p>CarStats.ie is a project of <a href="https://yes-analytics.com/" target="_blank" rel="noopener"><b>YeS Analytics</b></a>, an Irish data analytics brand that turns public data into clear, useful dashboards (<a href="https://www.linkedin.com/in/eugene-sierikov/" target="_blank" rel="noopener">Yevhen Sierikov</a>, data and BI analyst). YeS Analytics also builds dashboards and reporting for businesses: see <a href="https://yes-analytics.com/" target="_blank" rel="noopener">yes-analytics.com</a>.</p>
  </div>

  <div class="cv-card wide" id="using-the-figures">
    <h2>Using the figures</h2>
    <p>You are welcome to use our charts, tables and analysis in articles, reports, studies and posts, including commercial ones. They are shared under the <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">Creative Commons Attribution 4.0 licence (CC BY 4.0)</a>: the only condition is to credit CarStats.ie and link to the page the figures come from. The underlying figures come from SIMI and the CSO.</p>
    <p>Every chart has an <b>Embed</b> button for your website and a <b>CSV</b> button for the data behind it. Dashboards also have a <b>Cite</b> button that copies a ready-made reference, for example:</p>
    <p class="cv-callout" style="font-size:14px">CarStats.ie (2026). New cars in Ireland. https://carstats.ie/new-cars/ (accessed 19 December 2026). Licence: CC BY 4.0.</p>
  </div>

  <div class="cv-card wide">
    <h2>Contact</h2>
    <p>Questions, corrections or ideas: <a href="mailto:info@carstats.ie">info@carstats.ie</a>, or use the feedback form at the bottom of any page.</p>
  </div>
</div>
"""

if __name__ == "__main__":
    org = {"@context": "https://schema.org", "@type": "AboutPage", "name": "About CarStats.ie", "url": "https://carstats.ie/about/",
           "mainEntity": {"@type": "Organization", "name": "CarStats.ie", "url": "https://carstats.ie/", "email": "info@carstats.ie",
                          "parentOrganization": {"@type": "Organization", "name": "YeS Analytics", "url": "https://yes-analytics.com/"},
                          "founder": {"@type": "Person", "name": "Yevhen Sierikov", "jobTitle": "Data and BI Analyst",
                                      "sameAs": ["https://www.linkedin.com/in/eugene-sierikov/", "https://yes-analytics.com/"]}}}
    print("built", render("/about/", "About CarStats.ie: Independent Irish Car Market Statistics", "About CarStats.ie",
                          "A free, independent site that makes Ireland's official vehicle statistics easy to read, compare and share.",
                          "CarStats.ie is a free, independent site about Ireland's car market, a project of YeS Analytics. "
                          "Data from SIMI and the CSO, updated every month.",
                          "About", BODY, CSS, [org]))
