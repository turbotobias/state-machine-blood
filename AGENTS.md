# Changing this repository

```bash
blood check && blood test
python3 break.py                                            # plants a fault at a time, and each has to be refused
blood build shop -o shop/shop
python3 crash.py shop/shop /tmp/rows.db 20                  # kills programs at random, then: is all that was said true?
```

- `machine/machine.blood` is what a machine is and runs it, `prove.blood` tries every case, `saved.blood` saves it, and
  `memory.blood` stands in for a database. `sql/` is all the SQL.
- **A check is never lost.** What refuses less than before needs the reason in the commit, and a new check comes with a fault
  in `break.py`.
- The words of a move, the tables and the JSON are the same as in
  [state-machine-ts-effect](https://github.com/turbotobias/state-machine-ts-effect), which compares the two on random
  machines (`alike/alike.py`). Change them in both, or in neither.
- It is public: no product's name, path, data or rule in code, tests, commits or issues.
- A package names its sibling without a path, or nobody outside this repository can add it.
- A release: raise the tag in `README.md`, try its steps in a new folder, all of the above, commit, tag `vX.Y.Z`, push both.
