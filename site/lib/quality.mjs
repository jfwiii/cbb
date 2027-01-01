// A quarter of a game's closeness (or drama) counts whoever is playing; the rest scales with how
// good the teams are, q from 0 to 1. The same rule as quality() in pipeline/watch.py.
export const Q_FLOOR = 0.25;
export const discounted = (v, q) => v * (Q_FLOOR + (1 - Q_FLOOR) * q);
