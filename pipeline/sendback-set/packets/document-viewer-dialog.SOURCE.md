# SOURCE: document-viewer-dialog (pipeline #15, Low)
The document viewer (`widget-src/src/components/DocumentLightbox.tsx`) is not a proper dialog: no dialog role / modal semantics, focus stays behind it and is not returned on close. The upload window already does this right: reuse its pattern/helper.
Origin: Brad's agent asked for this on Nov 3 (#780 follow-up; later.md "Waiting on Austin's go (2026-11-03 evening)"). Re-check status: `code-standard/fixes-20261126-pipeline/RECONCILE.md` item 5 (still present, read only).
