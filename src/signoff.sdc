# Sign-off constraints: LibreLane's own base.sdc at 33.3 ns (30 MHz), the clock
# this design is advertised for. Place and route still aims at CLOCK_PERIOD
# (25 ns in config.json), which gives a faster layout than aiming at 33.3 ns.
set pnr_clock_period $::env(CLOCK_PERIOD)
set ::env(CLOCK_PERIOD) 33.333
source $::env(FALLBACK_SDC)
set ::env(CLOCK_PERIOD) $pnr_clock_period
