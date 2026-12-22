# Data source statement – HYDRA

HYDRA uses only open, officially published data. It uses **no real personal data**.

## Data used by the system

| Data | Source | Type | Licence | Used in |
| --- | --- | --- | --- | --- |
| Hourly rain forecast (next 24 h) | [Open-Meteo Forecast API](https://open-meteo.com/) | Open weather-model data from national weather services | CC BY 4.0 | `data/weather.py` |
| Hourly rain forecast (backup when Open-Meteo is busy or down) | [MET Norway Locationforecast](https://api.met.no/) – Norwegian Meteorological Institute | Open forecast data | CC BY 4.0 | `data/weather.py` |
| Ground height (elevation) | [Open-Meteo Elevation API](https://open-meteo.com/en/docs/elevation-api), based on Copernicus DEM GLO-90 (90 m); MET Norway terrain height as backup | Open digital elevation model | CC BY 4.0 (Open-Meteo API data) | `data/elevation.py` |
| Ground profile and heights on the maps | Open-Meteo Elevation API (Copernicus DEM) | Open digital elevation model | CC BY 4.0 | `terrain.py` |
| 3D valley view (heights) | [Terrain Tiles on AWS Open Data](https://registry.opendata.aws/terrain-tiles/) (Mapzen / Tilezen, Terrarium format) | Open elevation tiles | Mixed open licences, see the registry page | `terrain.py` |
| Terrain map background | [OpenTopoMap](https://opentopomap.org/) | Map tiles | CC BY-SA, data © OpenStreetMap contributors (ODbL) | `terrain.py` |
| Plain map background and 3D texture | [OpenStreetMap](https://www.openstreetmap.org/copyright) | Map tiles | © OpenStreetMap contributors (ODbL) | `terrain.py` |
| Outline of Jordan (home page) | Natural Earth via [mledoze/countries](https://github.com/mledoze/countries) | Country border | ODbL | `jordan_map.py` |
| Area points (site and upstream points of each wadi) | Chosen by the team from public maps | Coordinates only | – | `hydra_core/config.py` |

**Attribution:** weather data by Open-Meteo.com and by MET Norway; elevation data by Open-Meteo.com from the Copernicus DEM. Both weather sources publish their data under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). HYDRA reshapes the data (sums and peaks over 6 hours) before applying its rules.

**How the data is fetched:** live, at the moment of each assessment, with no API key. Results are cached in `data/cache/` (rain for 30 minutes, ground height permanently). If both weather sources fail, the result is **Unable to Assess**.
## References for the risk limits

These are cited in the technical description and are not used as live data:

- WMO Severe Weather Information Centre – heavy rain definition (50 mm in 24 h): https://severeweather.wmo.int/observation.html
- American Meteorological Society Glossary – rain intensity classes: https://glossary.ametsoc.org/w/index.php?curid=4721
- Jordan Times reports on the Zarqa Ma'in flood of 25 October 2018: https://jordantimes.com/node/313489

## Personal data

- No real personal data is collected, stored or used.
- The only names stored are the reviewer names typed on the Operator page, kept in the local SQLite database for the audit log. Test runs use test names only.
- Locations are chosen or entered by the user for a single assessment; they are not linked to any person.
- **My current location (GPS):** the browser asks the user for permission first. The location is used only for that check and is not saved on the device. If the result is Elevated Risk, the request sent to the admin holds the location rounded to about 100 m. If the user refuses, they can still choose an area from the list.
