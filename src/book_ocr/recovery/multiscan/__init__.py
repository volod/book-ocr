"""Multi-scan recovery: compare recovered scans of one edition, merge their best pages, approve.

`compare` aligns the pages of two or more finished runs into slots and recommends one scan or a
merge. `merge` copies each slot's winning page into a new source PDF and recovers it, reusing the
input runs' recognition. `approval` walks an operator through computed checks and a page sample
and records the verdict against the digests of what was judged.
"""
