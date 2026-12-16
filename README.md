# Sefer Compare

Finds likely mistakes in a digital copy of a sefer by comparing it with another copy of the same sefer: words that were
typed or scanned wrong, and passages that fell out. It runs on your own computer and needs only Python (3.10 or newer) -
nothing to install, no dictionary, no online service.

```
python compare.py copy.txt other.txt report.html
```

The report lists the places in the **first** copy that look wrong against the second. From two free copies of Shulchan
Aruch, Even HaEzer (Hebrew Wikisource against the Lemberg 1886 edition on Sefaria):

| where | the first copy | the second |
|---|---|---|
| 6:5 | לא היה שם **אתמלאה** מבטלין אותו | לא היה שם **אמתלאה** מבטלין אותו |
| 21:5 | פרק חזקת **הכתים** | פרק חזקת **הבתים** |

**These are places to look at, not mistakes.** Another copy may be another printing, with its own girsa. Read each one,
and look at a scan of the print before changing anything.

## What it lists

- **A word** one or two letters away from the other copy's, where the first copy's form is found nowhere else in it and
  the other form is (so a form the sefer always uses is not asked about). Left out: full or short spelling alone, final
  letters, abbreviations, a prefix letter, and another word altogether.
- **A missing passage** of 40 words or more, with the text going on both before and after it, and not found elsewhere in
  that copy.

`--thorough` asks about more: smaller gaps (8 words) and rarer words. Run it both ways round to check both copies.

## Files

In: `.txt` (a passage a line) or `.json` (`{"text": ...}` as in [Sefaria's export](https://github.com/Sefaria/Sefaria-Export);
the report then names the chapter and passage). Out: `.html` to read, `.csv` for a spreadsheet, `.json` for a program.

## What it cannot do

- It needs two copies made separately. Two copies of one typing have the same mistakes.
- Both must be in the same order, and at least 200 words.
- It does not know which copy is right.

To look for typos in one copy alone, see [Magiah](https://github.com/Nathaniel-260/magiah).

## Licence

GPL-3.0 or later ([LICENSE](LICENSE)): free to use and change, and what is made from it must stay as free. Made by [Sofer Books](https://soferbooks.com).
