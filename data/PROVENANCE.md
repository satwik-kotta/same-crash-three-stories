# Data provenance

Publisher: US National Highway Traffic Safety Administration (NHTSA), Office of Defects Investigation. Standing General Order 2021-01, incident reports for vehicles with Automated Driving Systems (ADS).

The files in `data/raw/` are NHTSA's public files, byte for byte. They were retrieved from static.nhtsa.gov on 2026-11-29 and taken from the public mirror at github.com/datasets/automated-vehicle-crashes, whose recorded checksums match NHTSA's files. `sgo.pipeline.load` refuses to run if a checksum does not match.

| File | NHTSA URL | sha256 |
|---|---|---|
| `raw/2021-2025/SGO-2021-01_Incident_Reports_ADS.csv` | https://static.nhtsa.gov/odi/ffdd/sgo-2021-01/Archive-2021-2025/SGO-2021-01_Incident_Reports_ADS.csv | `cb2b38a21e2ce5c2337dfa0cffe8d6fce5e422cf93fe4c78942eec5cf72f41ba` |
| `raw/2021-2025/SGO-2021-01_Data_Element_Definitions.pdf` | https://static.nhtsa.gov/odi/ffdd/sgo-2021-01/Archive-2021-2025/SGO-2021-01_Data_Element_Definitions.pdf | `df7569df7b7259a9bd59e3335d6929c15e46619cf80aaee2a33a253e727dedbc` |
| `raw/current/SGO-2021-01_Incident_Reports_ADS.csv` | https://static.nhtsa.gov/odi/ffdd/sgo-2021-01/SGO-2021-01_Incident_Reports_ADS.csv | `326809a7d3753dfd573c3a1ae4084eb3b18587970d083d589fa6fb0b5e9181f7` |
| `raw/current/SGO-2021-01_Data_Element_Definitions.pdf` | https://static.nhtsa.gov/odi/ffdd/sgo-2021-01/SGO-2021-01_Data_Element_Definitions.pdf | `8c01355d4851f4f1e5e3d729a8112991a4aa2a0e0b20416f08313174b2facfa3` |

The 2021-2025 file is NHTSA's frozen archive (reports through mid June 2025). The current file holds reports filed under the Third Amended order from 16 June 2025 and is replaced by NHTSA each month, so a newer download will have a different checksum and more rows.

NHTSA redacts confidential business information and personally identifiable information before publishing. Street addresses and coordinates are withheld, incident dates are given by month, and VINs are cut to 11 characters. This project uses no personal data.
