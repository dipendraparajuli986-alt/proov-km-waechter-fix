# What I checked, and what the agent got wrong

## What the agent got wrong
The first wear calculation used integer division, so a car close to its service limit could incorrectly show 0% wear. I also found that the kilometre-to-miles helper used 1.609 as a multiplier. That converts in the wrong direction; 100 km should be about 62.1 miles. A missing last-service reading also needed to be treated as unknown instead of as zero.

## What I checked before I accepted its work
I ran the repository's verify.py acceptance check. It confirmed that the wear calculation is no longer floored, a nearly worn car is flagged, a missing reading is handled, and the 15,000 km interval and 80% warning threshold still match settings.cfg. It also checked the nightly report, average wear, miles conversion, and the added missing-reading test. The first run passed 9 of 11 checks; the two remaining failures were this analysis file and these notes.

## What the data actually said
I compared the 26 cars that broke down with the 94 that did not. Kilometres since service showed the clearest difference: the breakdown group averaged about 11,678 km, versus about 7,261 km for the other group. Average daily kilometres and load factor were also higher on average for the breakdown group. Total odometer readings were almost the same (about 53,448 versus 53,302 km), and age was effectively identical (about 5.89 years in both groups). So total mileage and age were not useful separators in this sample. The risk score gives the most weight to kilometres since service, then daily use and load factor. It is a relative ranking for this dataset, not a guaranteed probability of failure.
