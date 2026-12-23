# Comparing a Platewise test run

1. In Platewise 2.2.5, finish the jobs you want to score. Open **Excel reports & accuracy** under Jobs. You can also open **Excel & accuracy** for a single completed job.
2. Choose **Export results to Excel** to save a report, including files with no detections. The batch export uses the latest submitted completed recognition job for each filename. It skips extraction-only jobs. Use unique filenames when testing different folders.
3. Load the reference workbook in the first box. Choose **Use completed jobs** or select your saved results workbook in the second box. The standalone file in 03-Reports accepts both workbooks offline in recent Chrome or Edge. Keep the original reference workbook even if you change the Platewise version.
4. Check the scoring options. By default only submitted filenames count. Enable **Count unsubmitted files as misses** for a full run. **Dataset labels and corrections only** removes visually transcribed examples. **Use reviewer corrections in report** evaluates the final human-assisted result. The reference correction column always takes priority.
5. Select **Download comparison Excel** for Summary, ByFolder, Files and Vehicles. Use the file filter to investigate errors. A displayed filter never removes records from the downloaded comparison.

## Reading the numbers

One reference can match one vehicle in the same file. Filename matching ignores path and case but preserves the extension. Normalization converts Persian and Arabic digits to Latin and removes spaces, dots, and hyphens. Case is ignored. Alternative readings do not earn credit. Matched full plates take priority. A partial must have the same length, question marks in unread positions, at least 70% coverage and no conflicting visible characters.

Exact recall divides exact matches by eligible references. Precision divides exact matches by nonblank readings on scored files. F1 balances the two rates. Exact file sets require the complete set of eligible plates without additional results. An incorrect reading may leave a reference unmatched and an extra prediction. Do not sum these as independent errors. Empty denominators return n/a.

Partial, disputed and unreadable labels need a confirmed correction before scoring. If a file has no eligible references it is outside the score. A file with both held and eligible labels can have unmatched readings for the held vehicles. The video reference covers selected sightings only. Check unmatched readings against the footage before calling them false alarms. Use a complete independent reference for a formal precision or recall benchmark.
