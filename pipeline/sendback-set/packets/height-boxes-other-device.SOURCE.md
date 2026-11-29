# SOURCE: height-boxes-other-device (pipeline #10, Low)
Height boxes stay stale when another device sets height to 5 ft 7 in and then back to the 5 ft 10 in originally typed here: boxes should show 5 ft 10 in and do not.
Code: `widget-src/src/components/HeightField.tsx:16-18`. Parked as #745 follow-up (later.md "Waiting on Austin's go (2026-11-03 evening)").
Witness: `code-standard/fixes-20261126-pipeline/reconcile-witness/item5-HeightField.reconcile-item5.test.tsx`, log `code-standard/fixes-20261126-pipeline/reconcile-witness/item5-height.log`. The operator agent re-ran it at 2d6457fa: fails.
Same file as erase-height-boxes: start after that slug is READY, stacked on it if the code overlaps; merge-tree against it.
