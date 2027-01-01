# Data Cleaning Report

Rows before: 126  
Rows after: 120

## Issues detected (affected raw rows)
- Exact duplicate rows: 6
- Dates not in YYYY-MM-DD: 58
- City spacing or capitalisation: 35
- Prices with symbols or commas: 27
- Missing quantities: 10
- Inconsistent status values: 51

## Issues not detected
- Unrecognised or missing dates
- Missing or invalid prices
- Invalid quantities
- Unknown status values
- Extra spaces in other text

## Corrected
- Exact duplicate rows
- Dates not in YYYY-MM-DD
- City spacing or capitalisation
- Prices with symbols or commas
- Inconsistent status values

## Needs manual attention
- 10 missing quantity: ORD-1021, ORD-1024, ORD-1028, ORD-1032, ORD-1046, ORD-1058, ORD-1068, ORD-1071, ORD-1082, ORD-1097

## Delivered revenue by city
```
   city  orders  revenue_inr
   Pune      10      23609.0
 Jaipur      11      18804.0
Lucknow      11      18788.0
 Mumbai       9      18273.0
 Indore       7      15926.0
 Nagpur       6      12019.0
```
Total: INR 107,419  
Delivered orders left out (missing data): 4

Assumption: dates written as 04/10/2026 are day/month/year.
