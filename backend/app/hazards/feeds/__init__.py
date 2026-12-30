"""
Everything Tayari asks the outside world about the Earth, one file per question.

All of it is public and needs no key. A feed that fails returns None (or an empty list where
its docstring says so) rather than raising, so an outage costs one hazard and not the page.
Failures are never cached. Good answers are kept for as long as they stay true: a week for a
climate, a day for old earthquakes, three minutes for new ones.
"""
