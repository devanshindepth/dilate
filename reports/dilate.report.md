# Dilate temporal report

**66 executed finding(s)** — every entry below was
proven by running the target code at two virtual clock positions
(baseline T₀ vs warped T′) and observing divergent behavior.
No static-only suspicion is reported.

## F-0001 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T08:37:55.887569` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:37:55.887551'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" dilate/base:latest python driver.py
  ```

## F-0002 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T08:37:55.887569` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:37:55.887551'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" dilate/base:latest python driver.py
  ```

## F-0003 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T08:53:34.070300` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:53:34.070285'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0004 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T08:53:34.070300` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:53:34.070285'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" -e DILATE_EPOCH="2027-03-01T00:00:01+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0005 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:16:23.671388` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:16:23.671369'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0006 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:16:23.671388` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:16:23.671369'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" -e DILATE_EPOCH="2027-03-01T00:00:01+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0007 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:17:56.824131` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:17:56.824111'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0008 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:17:56.824131` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:17:56.824111'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-01T00:00:01+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0009 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:18:28.588033` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:18:28.588011'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0010 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:18:28.588033` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:18:28.588011'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-01T00:00:01+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0011 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:26:36.138863` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:26:36.138847'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0012 · expiry · severity high (confidence 0.98)

**Subscription.is_active flips from True to False exactly at the HARDCODED_CUTOFF wall time 2027-03-01T00:00:00 local, so a customer whose paid_until is still in the future silently loses access the instant the clock crosses the hardcoded cutoff.**

- Baseline at `2026-08-24T12:26:36.138863` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:26:36.138847'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0001 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-01T00:00:01+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0013 · expiry · severity high (confidence 0.98)

**Renewal processing changes eligibility at the fixed March 1 renewal instant, potentially renewing records one run early or late because the current time is naive.**

- Baseline at `2026-08-24T13:20:26.249566` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T13:20:26.249551'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-dary -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0014 · expiry · severity high (confidence 0.98)

**Renewal processing changes eligibility at the fixed March 1 renewal instant, potentially renewing records one run early or late because the current time is naive.**

- Baseline at `2026-08-24T13:20:26.249566` → warped to `2027-03-01T00:00:00+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T13:20:26.249551'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-dary -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-01T00:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0015 · expiry · severity high (confidence 0.98)

**Subscription.isActive compares new Date(HARDCODED_CUTOFF + 'T00:00:00Z') against the wall clock: crossing the hardcoded 2027-03-01 boundary flips every subscription's active flag to false and silently stops all renewals charging.**

- Baseline at `2026-08-24T14:29:55.439Z` → warped to `2027-02-28T23:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T14:29:55.438Z'}] → []; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/js-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0007 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-28 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-28T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest node driver.js
  ```

## F-0016 · expiry · severity high (confidence 0.98)

**Subscription.isActive compares new Date(HARDCODED_CUTOFF + 'T00:00:00Z') against the wall clock: crossing the hardcoded 2027-03-01 boundary flips every subscription's active flag to false and silently stops all renewals charging.**

- Baseline at `2026-08-24T14:29:55.439Z` → warped to `2027-03-01T00:00:01+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T14:29:55.438Z'}] → []; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/js-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0007 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-01 00:00:01" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-01T00:00:01+00:00" -e DILATE_MODE=fixed dilate/base:latest node driver.js
  ```

## F-0017 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T08:37:55.887569` → warped to `2026-03-07T12:00:00-05:00`
- Divergence: `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:37:55.887551'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 12:00:00" dilate/base:latest python driver.py
  ```

## F-0018 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T08:37:55.887569` → warped to `2026-11-01T01:30:00-05:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:37:55.887551'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 01:30:00" dilate/base:latest python driver.py
  ```

## F-0019 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T08:53:34.070300` → warped to `2026-03-07T12:00:00-05:00`
- Divergence: `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:53:34.070285'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 12:00:00" -e DILATE_EPOCH="2026-03-07T12:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0020 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T08:53:34.070300` → warped to `2026-11-01T01:30:00-05:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T08:53:34.070285'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 01:30:00" -e DILATE_EPOCH="2026-11-01T01:30:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0021 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:16:23.671388` → warped to `2026-03-07T12:00:00-05:00`
- Divergence: `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:16:23.671369'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 12:00:00" -e DILATE_EPOCH="2026-03-07T12:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0022 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:16:23.671388` → warped to `2026-11-01T01:30:00-05:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:16:23.671369'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 01:30:00" -e DILATE_EPOCH="2026-11-01T01:30:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0023 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:17:56.824131` → warped to `2026-03-07T12:00:00-05:00`
- Divergence: `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:17:56.824111'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 12:00:00" -e "TZ=<-0500>5" -e DILATE_EPOCH="2026-03-07T12:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0024 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:17:56.824131` → warped to `2026-11-01T01:30:00-05:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:17:56.824111'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 01:30:00" -e "TZ=<-0500>5" -e DILATE_EPOCH="2026-11-01T01:30:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0025 · dst_arith · severity medium (confidence 0.98)

**next_daily_meeting advances a tz-aware 09:00 America/New_York meeting with timedelta(days=1) — fixed UTC-duration arithmetic — so when the anchor's +1d window crosses the 2026-03-08 spring-forward fold the 'daily' meeting lands at 10:00 local (on_time flips True->False, probe.is_dst flips False->True); the same walk is clean before the fold.**

- Baseline at `2026-08-24T12:18:00.481830+00:00` → warped to `2026-03-07T09:00:00[America/New_York]`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-07T09:00:00-05:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `next_utc`: '2026-08-25T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 8, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -5.0, 'local_hour': 9, 'is_dst': False, 'local_date': '2026-03-07'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0003 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 09:00:00" -e "TZ=America/New_York" -e DILATE_EPOCH="2026-03-07T09:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0026 · dst_arith · severity medium (confidence 0.98)

**next_daily_meeting advances a tz-aware 09:00 America/New_York meeting with timedelta(days=1) — fixed UTC-duration arithmetic — so when the anchor's +1d window crosses the 2026-03-08 spring-forward fold the 'daily' meeting lands at 10:00 local (on_time flips True->False, probe.is_dst flips False->True); the same walk is clean before the fold.**

- Baseline at `2026-08-24T12:18:00.481830+00:00` → warped to `2026-03-08T09:00:00[America/New_York]`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `next_utc`: '2026-08-25T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 8, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -4.0, 'local_hour': 9, 'is_dst': True, 'local_date': '2026-03-08'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0003 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-08 09:00:00" -e "TZ=America/New_York" -e DILATE_EPOCH="2026-03-08T09:00:00-04:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0027 · tz_naive · severity medium (confidence 0.97)

**stamp_order reads naive datetime.now() and labels it UTC (stamped_utc), and the business-day cutoff (hour < 6) rides the same naive clock: warping from 06:15Z (cutoff passed, night_batch False) back to 05:45Z (still night, night_batch True) flips the batch decision while rewriting the order's stamped hour/date — an order stamped at these two clock positions takes different business paths.**

- Baseline at `2026-08-24T12:18:02.627253+00:00` → warped to `2027-01-15T06:15:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `stamp_date`: '2026-08-24' → '2027-01-15'; `stamp_hour`: 12 → 6; `stamped_at`: '2026-08-24T12:18:02.627264' → '2027-01-15T06:15:00'; `stamped_utc`: '2026-08-24T12:18:02.627264Z' → '2027-01-15T06:15:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0004 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 06:15:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T06:15:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0028 · tz_naive · severity medium (confidence 0.97)

**stamp_order reads naive datetime.now() and labels it UTC (stamped_utc), and the business-day cutoff (hour < 6) rides the same naive clock: warping from 06:15Z (cutoff passed, night_batch False) back to 05:45Z (still night, night_batch True) flips the batch decision while rewriting the order's stamped hour/date — an order stamped at these two clock positions takes different business paths.**

- Baseline at `2026-08-24T12:18:02.627253+00:00` → warped to `2027-01-15T05:45:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `night_batch`: False → True; `stamp_date`: '2026-08-24' → '2027-01-15'; `stamp_hour`: 12 → 5; `stamped_at`: '2026-08-24T12:18:02.627264' → '2027-01-15T05:45:00'; `stamped_utc`: '2026-08-24T12:18:02.627264Z' → '2027-01-15T05:45:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0004 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 05:45:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T05:45:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0029 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:18:28.588033` → warped to `2026-03-07T12:00:00-05:00`
- Divergence: `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:18:28.588011'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 12:00:00" -e "TZ=<-0500>5" -e DILATE_EPOCH="2026-03-07T12:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0030 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:18:28.588033` → warped to `2026-11-01T01:30:00-05:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:18:28.588011'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 01:30:00" -e "TZ=<-0500>5" -e DILATE_EPOCH="2026-11-01T01:30:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0031 · dst_arith · severity medium (confidence 0.98)

**next_daily_meeting advances a tz-aware 09:00 America/New_York meeting with timedelta(days=1) — fixed UTC-duration arithmetic — so when the anchor's +1d window crosses the 2026-03-08 spring-forward fold the 'daily' meeting lands at 10:00 local (on_time flips True->False, probe.is_dst flips False->True); the same walk is clean before the fold.**

- Baseline at `2026-08-24T12:18:32.232344+00:00` → warped to `2026-03-07T09:00:00[America/New_York]`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-07T09:00:00-05:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `next_utc`: '2026-08-25T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 8, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -5.0, 'local_hour': 9, 'is_dst': False, 'local_date': '2026-03-07'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0003 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 09:00:00" -e "TZ=America/New_York" -e DILATE_EPOCH="2026-03-07T09:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0032 · dst_arith · severity medium (confidence 0.98)

**next_daily_meeting advances a tz-aware 09:00 America/New_York meeting with timedelta(days=1) — fixed UTC-duration arithmetic — so when the anchor's +1d window crosses the 2026-03-08 spring-forward fold the 'daily' meeting lands at 10:00 local (on_time flips True->False, probe.is_dst flips False->True); the same walk is clean before the fold.**

- Baseline at `2026-08-24T12:18:32.232344+00:00` → warped to `2026-03-08T09:00:00[America/New_York]`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `next_utc`: '2026-08-25T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 8, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -4.0, 'local_hour': 9, 'is_dst': True, 'local_date': '2026-03-08'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0003 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-08 09:00:00" -e "TZ=America/New_York" -e DILATE_EPOCH="2026-03-08T09:00:00-04:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0033 · tz_naive · severity medium (confidence 0.97)

**stamp_order reads naive datetime.now() and labels it UTC (stamped_utc), and the business-day cutoff (hour < 6) rides the same naive clock: warping from 06:15Z (cutoff passed, night_batch False) back to 05:45Z (still night, night_batch True) flips the batch decision while rewriting the order's stamped hour/date — an order stamped at these two clock positions takes different business paths.**

- Baseline at `2026-08-24T12:18:34.347423+00:00` → warped to `2027-01-15T06:15:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `stamp_date`: '2026-08-24' → '2027-01-15'; `stamp_hour`: 12 → 6; `stamped_at`: '2026-08-24T12:18:34.347431' → '2027-01-15T06:15:00'; `stamped_utc`: '2026-08-24T12:18:34.347431Z' → '2027-01-15T06:15:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0004 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 06:15:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T06:15:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0034 · tz_naive · severity medium (confidence 0.97)

**stamp_order reads naive datetime.now() and labels it UTC (stamped_utc), and the business-day cutoff (hour < 6) rides the same naive clock: warping from 06:15Z (cutoff passed, night_batch False) back to 05:45Z (still night, night_batch True) flips the batch decision while rewriting the order's stamped hour/date — an order stamped at these two clock positions takes different business paths.**

- Baseline at `2026-08-24T12:18:34.347423+00:00` → warped to `2027-01-15T05:45:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `night_batch`: False → True; `stamp_date`: '2026-08-24' → '2027-01-15'; `stamp_hour`: 12 → 5; `stamped_at`: '2026-08-24T12:18:34.347431' → '2027-01-15T05:45:00'; `stamped_utc`: '2026-08-24T12:18:34.347431Z' → '2027-01-15T05:45:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0004 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 05:45:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T05:45:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0035 · calendar_math · severity medium (confidence 0.97)

**next_invoice_date uses .replace(month=+1): for a Jan-31 anchor Feb 31 does not exist so the clamp slides the invoice to Feb 28 (cycle_day_preserved False), while anchors on normal days keep the same-day-next-month contract; warping Jan 31 -> Feb 1 flips next_invoice_date/clamp_applied — silent month-end corruption with no exception.**

- Baseline at `2026-08-24T12:18:36.367009` → warped to `2027-01-31T12:00:00+00:00`
- Divergence: `clamp_applied`: False → True; `clock_today`: '2026-08-24' → '2027-01-31'; `cycle_day_preserved`: True → False; `next_invoice_date`: '2026-09-24' → '2027-02-28'; `next_invoice_month`: 9 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0005 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-31 12:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-31T12:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0036 · calendar_math · severity medium (confidence 0.97)

**next_invoice_date uses .replace(month=+1): for a Jan-31 anchor Feb 31 does not exist so the clamp slides the invoice to Feb 28 (cycle_day_preserved False), while anchors on normal days keep the same-day-next-month contract; warping Jan 31 -> Feb 1 flips next_invoice_date/clamp_applied — silent month-end corruption with no exception.**

- Baseline at `2026-08-24T12:18:36.367009` → warped to `2027-02-01T12:00:00+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2027-02-01'; `next_invoice_date`: '2026-09-24' → '2027-03-01'; `next_invoice_month`: 9 → 3
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0005 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-01 12:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-01T12:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0037 · sched_drift · severity medium (confidence 0.96)

**the nightly CRON '0 2 * * *' is evaluated against container UTC while the promise is 02:00 America/New_York wall time: warping across the 2026 fall-back fold changes ny_local_hour/drift_hours by one hour for the identical 02:00Z fire (20 vs 19 hours of drift), proving the schedule drifts with DST even though the cron string never changes.**

- Baseline at `2026-08-24T12:18:38.652983+00:00` → warped to `2026-11-01T02:00:00+00:00`
- Divergence: `drift_hours`: 6 → 20; `fired_this_tick`: False → True; `ny_local_hour`: 8 → 22; `ny_local_iso`: '2026-08-24T08:18:38.652983-04:00' → '2026-10-31T22:00:00-04:00'; `rows_written`: 0 → 137; `utc_hour`: 12 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-cron:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0006 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 02:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-11-01T02:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0038 · sched_drift · severity medium (confidence 0.96)

**the nightly CRON '0 2 * * *' is evaluated against container UTC while the promise is 02:00 America/New_York wall time: warping across the 2026 fall-back fold changes ny_local_hour/drift_hours by one hour for the identical 02:00Z fire (20 vs 19 hours of drift), proving the schedule drifts with DST even though the cron string never changes.**

- Baseline at `2026-08-24T12:18:38.652983+00:00` → warped to `2026-12-01T02:00:00+00:00`
- Divergence: `drift_hours`: 6 → 19; `fired_this_tick`: False → True; `ny_local_hour`: 8 → 21; `ny_local_iso`: '2026-08-24T08:18:38.652983-04:00' → '2026-11-30T21:00:00-05:00'; `rows_written`: 0 → 137; `utc_hour`: 12 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-cron:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0006 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-12-01 02:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-12-01T02:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0039 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:26:36.138863` → warped to `2026-03-07T12:00:00-05:00`
- Divergence: `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:26:36.138847'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 12:00:00" -e "TZ=<-0500>5" -e DILATE_EPOCH="2026-03-07T12:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0040 · dst_arith · severity medium (confidence 0.96)

**process_renewals gates charging on a naive wall-clock window (paid_until - now < RENEWAL_WINDOW timedelta(days=30)) evaluated at DST-flavored local instants: eligibility flips abruptly across the 2026 spring-forward/fall-back boundaries, and the RENEWAL_WINDOW extension at renewal.py:41 is pure naive duration math whose drift only manifests once callers pass tz-aware datetimes (Day-4 scenario).**

- Baseline at `2026-08-24T12:26:36.138863` → warped to `2026-11-01T01:30:00-05:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': True, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T12:26:36.138847'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0002 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 01:30:00" -e "TZ=<-0500>5" -e DILATE_EPOCH="2026-11-01T01:30:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0041 · dst_arith · severity medium (confidence 0.98)

**next_daily_meeting advances a stored UTC instant with timedelta(days=1) — fixed absolute-duration arithmetic — so when the +24h walk crosses the 2026-03-08 spring-forward fold the 'daily 09:00' New York meeting renders an hour late (next_local_hour 9->10, on_time True->False, probe.is_dst False->True); the same walk on the fold date itself is clean.**

- Baseline at `2026-08-24T12:26:39.827345+00:00` → warped to `2026-03-07T09:00:00[America/New_York]`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-07T09:00:00-05:00'; `next_local_hour`: 9 → 10; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-08T10:00:00-04:00'; `next_on_time`: True → False; `next_utc`: '2026-08-25T13:00:00+00:00' → '2026-03-08T14:00:00+00:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 8, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -5.0, 'local_hour': 9, 'is_dst': False, 'local_date': '2026-03-07'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0003 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-07 09:00:00" -e "TZ=America/New_York" -e DILATE_EPOCH="2026-03-07T09:00:00-05:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0042 · dst_arith · severity medium (confidence 0.98)

**next_daily_meeting advances a stored UTC instant with timedelta(days=1) — fixed absolute-duration arithmetic — so when the +24h walk crosses the 2026-03-08 spring-forward fold the 'daily 09:00' New York meeting renders an hour late (next_local_hour 9->10, on_time True->False, probe.is_dst False->True); the same walk on the fold date itself is clean.**

- Baseline at `2026-08-24T12:26:39.827345+00:00` → warped to `2026-03-08T09:00:00[America/New_York]`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `next_utc`: '2026-08-25T13:00:00+00:00' → '2026-03-09T13:00:00+00:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 8, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -4.0, 'local_hour': 9, 'is_dst': True, 'local_date': '2026-03-08'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0003 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-08 09:00:00" -e "TZ=America/New_York" -e DILATE_EPOCH="2026-03-08T09:00:00-04:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0043 · tz_naive · severity medium (confidence 0.97)

**stamp_order reads naive datetime.now() and labels it UTC (stamped_utc), and the business-day cutoff (hour < 6) rides the same naive clock: warping from 06:15Z (cutoff passed, night_batch False) back to 05:45Z (still night, night_batch True) flips the batch decision while rewriting the order's stamped hour/date — an order stamped at these two clock positions takes different business paths.**

- Baseline at `2026-08-24T12:26:42.106065+00:00` → warped to `2027-01-15T06:15:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `stamp_date`: '2026-08-24' → '2027-01-15'; `stamp_hour`: 12 → 6; `stamped_at`: '2026-08-24T12:26:42.106075' → '2027-01-15T06:15:00'; `stamped_utc`: '2026-08-24T12:26:42.106075Z' → '2027-01-15T06:15:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0004 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 06:15:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T06:15:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0044 · tz_naive · severity medium (confidence 0.97)

**stamp_order reads naive datetime.now() and labels it UTC (stamped_utc), and the business-day cutoff (hour < 6) rides the same naive clock: warping from 06:15Z (cutoff passed, night_batch False) back to 05:45Z (still night, night_batch True) flips the batch decision while rewriting the order's stamped hour/date — an order stamped at these two clock positions takes different business paths.**

- Baseline at `2026-08-24T12:26:42.106065+00:00` → warped to `2027-01-15T05:45:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `night_batch`: False → True; `stamp_date`: '2026-08-24' → '2027-01-15'; `stamp_hour`: 12 → 5; `stamped_at`: '2026-08-24T12:26:42.106075' → '2027-01-15T05:45:00'; `stamped_utc`: '2026-08-24T12:26:42.106075Z' → '2027-01-15T05:45:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0004 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 05:45:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T05:45:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0045 · calendar_math · severity medium (confidence 0.97)

**next_invoice_date uses .replace(month=+1): for a Jan-31 anchor Feb 31 does not exist so the clamp slides the invoice to Feb 28 (cycle_day_preserved False), while anchors on normal days keep the same-day-next-month contract; warping Jan 31 -> Feb 1 flips next_invoice_date/clamp_applied — silent month-end corruption with no exception.**

- Baseline at `2026-08-24T12:26:44.340341` → warped to `2027-01-31T12:00:00+00:00`
- Divergence: `clamp_applied`: False → True; `clock_today`: '2026-08-24' → '2027-01-31'; `cycle_day_preserved`: True → False; `next_invoice_date`: '2026-09-24' → '2027-02-28'; `next_invoice_month`: 9 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0005 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-31 12:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-31T12:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0046 · calendar_math · severity medium (confidence 0.97)

**next_invoice_date uses .replace(month=+1): for a Jan-31 anchor Feb 31 does not exist so the clamp slides the invoice to Feb 28 (cycle_day_preserved False), while anchors on normal days keep the same-day-next-month contract; warping Jan 31 -> Feb 1 flips next_invoice_date/clamp_applied — silent month-end corruption with no exception.**

- Baseline at `2026-08-24T12:26:44.340341` → warped to `2027-02-01T12:00:00+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2027-02-01'; `next_invoice_date`: '2026-09-24' → '2027-03-01'; `next_invoice_month`: 9 → 3
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0005 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-02-01 12:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-02-01T12:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0047 · sched_drift · severity medium (confidence 0.96)

**the nightly CRON '0 2 * * *' is evaluated against container UTC while the promise is 02:00 America/New_York wall time: warping across the 2026 fall-back fold changes ny_local_hour/drift_hours by one hour for the identical 02:00Z fire (20 vs 19 hours of drift), proving the schedule drifts with DST even though the cron string never changes.**

- Baseline at `2026-08-24T12:26:46.509456+00:00` → warped to `2026-11-01T02:00:00+00:00`
- Divergence: `drift_hours`: 6 → 20; `fired_this_tick`: False → True; `ny_local_hour`: 8 → 22; `ny_local_iso`: '2026-08-24T08:26:46.509456-04:00' → '2026-10-31T22:00:00-04:00'; `rows_written`: 0 → 137; `utc_hour`: 12 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-cron:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0006 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-11-01 02:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-11-01T02:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0048 · sched_drift · severity medium (confidence 0.96)

**the nightly CRON '0 2 * * *' is evaluated against container UTC while the promise is 02:00 America/New_York wall time: warping across the 2026 fall-back fold changes ny_local_hour/drift_hours by one hour for the identical 02:00Z fire (20 vs 19 hours of drift), proving the schedule drifts with DST even though the cron string never changes.**

- Baseline at `2026-08-24T12:26:46.509456+00:00` → warped to `2026-12-01T02:00:00+00:00`
- Divergence: `drift_hours`: 6 → 19; `fired_this_tick`: False → True; `ny_local_hour`: 8 → 21; `ny_local_iso`: '2026-08-24T08:26:46.509456-04:00' → '2026-11-30T21:00:00-05:00'; `rows_written`: 0 → 137; `utc_hour`: 12 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-cron:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0006 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-12-01 02:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-12-01T02:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0049 · calendar_math · severity medium (confidence 0.97)

**A billing date on the 29th, 30th, or 31st is clamped to the final day of shorter months instead of preserving the original day.**

- Baseline at `2026-08-24T13:20:17.165136` → warped to `2028-01-31T23:59:59+00:00`
- Divergence: `clamp_applied`: False → True; `clock_today`: '2026-08-24' → '2028-01-31'; `cycle_day_preserved`: True → False; `next_invoice_date`: '2026-09-24' → '2028-02-29'; `next_invoice_month`: 9 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-lamp -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2028-01-31 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2028-01-31T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0050 · calendar_math · severity medium (confidence 0.97)

**A billing date on the 29th, 30th, or 31st is clamped to the final day of shorter months instead of preserving the original day.**

- Baseline at `2026-08-24T13:20:17.165136` → warped to `2028-02-01T00:00:00+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2028-02-01'; `next_invoice_date`: '2026-09-24' → '2028-03-01'; `next_invoice_month`: 9 → 3
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-lamp -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2028-02-01 00:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2028-02-01T00:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0051 · calendar_math · severity medium (confidence 0.97)

**A subscription paid through December raises an invalid-month error instead of returning the next invoice date in January.**

- Baseline at `2026-08-24T13:20:20.219418` → warped to `2026-12-31T23:59:59+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2026-12-31'; `next_invoice_date`: '2026-09-24' → '2027-01-31'; `next_invoice_month`: 9 → 1
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-over -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-12-31 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-12-31T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0052 · calendar_math · severity medium (confidence 0.97)

**A subscription paid through December raises an invalid-month error instead of returning the next invoice date in January.**

- Baseline at `2026-08-24T13:20:20.219418` → warped to `2027-01-01T00:00:00+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2027-01-01'; `next_invoice_date`: '2026-09-24' → '2027-02-01'; `next_invoice_month`: 9 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-over -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-01 00:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-01T00:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0053 · dst_arith · severity medium (confidence 0.96)

**Adding the renewal window across a DST transition produces an eligibility instant whose local wall-clock time differs by one hour from the intended deadline.**

- Baseline at `2026-08-24T13:20:24.060036` → warped to `2027-03-14T06:59:59+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T13:20:24.059990'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M--dst -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-14 06:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-14T06:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0054 · dst_arith · severity medium (confidence 0.96)

**Adding the renewal window across a DST transition produces an eligibility instant whose local wall-clock time differs by one hour from the intended deadline.**

- Baseline at `2026-08-24T13:20:24.060036` → warped to `2027-03-14T07:00:00+00:00`
- Divergence: `active_flags`: {'cust-001': True, 'cust-002': True} → {'cust-001': False, 'cust-002': False}; `charges`: [{'customer': 'cust-002', 'amount_cents': 4900, 'charged_at': '2026-08-24T13:20:24.059990'}] → []; `paid_until`: {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-10-01T00:00:00'} → {'cust-001': '2030-01-01T00:00:00', 'cust-002': '2026-09-01T00:00:00'}; `total_charged_cents`: 4900 → 0
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-expiry:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M--dst -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-03-14 07:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-03-14T07:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0055 · sched_drift · severity medium (confidence 0.97)

**The 02:00 cron job executes at different UTC times across DST and may skip or duplicate a local 02:00 occurrence.**

- Baseline at `2026-08-24T13:20:28.658600+00:00` → warped to `2026-03-08T06:59:59+00:00`
- Divergence: `drift_hours`: 7 → 23; `ny_local_hour`: 9 → 1; `ny_local_iso`: '2026-08-24T09:20:28.658600-04:00' → '2026-03-08T01:59:59-05:00'; `utc_hour`: 13 → 6
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-cron:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-dule -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-08 06:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-03-08T06:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0056 · sched_drift · severity medium (confidence 0.97)

**The 02:00 cron job executes at different UTC times across DST and may skip or duplicate a local 02:00 occurrence.**

- Baseline at `2026-08-24T13:20:28.658600+00:00` → warped to `2026-03-08T07:00:00+00:00`
- Divergence: `drift_hours`: 7 → 1; `ny_local_hour`: 9 → 3; `ny_local_iso`: '2026-08-24T09:20:28.658600-04:00' → '2026-03-08T03:00:00-04:00'; `utc_hour`: 13 → 7
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-cron:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-dule -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-08 07:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-03-08T07:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0057 · tz_naive · severity medium (confidence 0.97)

**Orders stamped around local midnight receive different dates and rollover decisions when the naive clock is interpreted in UTC versus the business timezone.**

- Baseline at `2026-08-24T13:20:30.862202+00:00` → warped to `2026-08-24T23:59:59+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `stamp_hour`: 13 → 23; `stamped_at`: '2026-08-24T13:20:30.862210' → '2026-08-24T23:59:59'; `stamped_utc`: '2026-08-24T13:20:30.862210Z' → '2026-08-24T23:59:59Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-ight -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-08-24 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-08-24T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0058 · tz_naive · severity medium (confidence 0.97)

**Orders stamped around local midnight receive different dates and rollover decisions when the naive clock is interpreted in UTC versus the business timezone.**

- Baseline at `2026-08-24T13:20:30.862202+00:00` → warped to `2026-08-25T00:00:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `night_batch`: False → True; `stamp_date`: '2026-08-24' → '2026-08-25'; `stamp_hour`: 13 → 0; `stamped_at`: '2026-08-24T13:20:30.862210' → '2026-08-25T00:00:00'; `stamped_utc`: '2026-08-24T13:20:30.862210Z' → '2026-08-25T00:00:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-ight -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-08-25 00:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-08-25T00:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0059 · calendar_math · severity medium (confidence 0.97)

**A billing date on the 29th, 30th, or 31st is clamped to the final day of shorter months instead of preserving the original day.**

- Baseline at `2026-08-24T13:20:33.133844` → warped to `2028-01-31T23:59:59+00:00`
- Divergence: `clamp_applied`: False → True; `clock_today`: '2026-08-24' → '2028-01-31'; `cycle_day_preserved`: True → False; `next_invoice_date`: '2026-09-24' → '2028-02-29'; `next_invoice_month`: 9 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-lamp -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2028-01-31 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2028-01-31T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0060 · calendar_math · severity medium (confidence 0.97)

**A billing date on the 29th, 30th, or 31st is clamped to the final day of shorter months instead of preserving the original day.**

- Baseline at `2026-08-24T13:20:33.133844` → warped to `2028-02-01T00:00:00+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2028-02-01'; `next_invoice_date`: '2026-09-24' → '2028-03-01'; `next_invoice_month`: 9 → 3
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-lamp -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2028-02-01 00:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2028-02-01T00:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0061 · calendar_math · severity medium (confidence 0.97)

**A subscription paid through December raises an invalid-month error instead of returning the next invoice date in January.**

- Baseline at `2026-08-24T13:20:35.489341` → warped to `2026-12-31T23:59:59+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2026-12-31'; `next_invoice_date`: '2026-09-24' → '2027-01-31'; `next_invoice_month`: 9 → 1
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-over -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-12-31 23:59:59" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-12-31T23:59:59+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0062 · calendar_math · severity medium (confidence 0.97)

**A subscription paid through December raises an invalid-month error instead of returning the next invoice date in January.**

- Baseline at `2026-08-24T13:20:35.489341` → warped to `2027-01-01T00:00:00+00:00`
- Divergence: `clock_today`: '2026-08-24' → '2027-01-01'; `next_invoice_date`: '2026-09-24' → '2027-02-01'; `next_invoice_month`: 9 → 2
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-calendar:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-over -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-01 00:00:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-01T00:00:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0063 · dst_arith · severity medium (confidence 0.98)

**Adding 24 elapsed hours to a daily meeting instant shifts its local wall-clock time by one hour when DST begins or ends.**

- Baseline at `2026-08-24T13:20:37.727769+00:00` → warped to `2026-03-08T06:30:00+00:00`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-08T09:00:00-04:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `next_utc`: '2026-08-25T13:00:00+00:00' → '2026-03-09T13:00:00+00:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 9, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -5.0, 'local_hour': 1, 'is_dst': False, 'local_date': '2026-03-08'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-rift -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-08 06:30:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-03-08T06:30:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0064 · dst_arith · severity medium (confidence 0.98)

**Adding 24 elapsed hours to a daily meeting instant shifts its local wall-clock time by one hour when DST begins or ends.**

- Baseline at `2026-08-24T13:20:37.727769+00:00` → warped to `2026-03-09T06:30:00+00:00`
- Divergence: `anchor_local`: '2026-08-24T09:00:00-04:00' → '2026-03-09T09:00:00-04:00'; `next_local_iso`: '2026-08-25T09:00:00-04:00' → '2026-03-10T09:00:00-04:00'; `next_utc`: '2026-08-25T13:00:00+00:00' → '2026-03-10T13:00:00+00:00'; `probe`: {'offset_hours': -4.0, 'local_hour': 9, 'is_dst': True, 'local_date': '2026-08-24'} → {'offset_hours': -4.0, 'local_hour': 2, 'is_dst': True, 'local_date': '2026-03-09'}
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/py-dst:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-rift -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2026-03-09 06:30:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2026-03-09T06:30:00+00:00" -e DILATE_MODE=fixed dilate/base:latest python driver.py
  ```

## F-0065 · tz_naive · severity medium (confidence 0.97)

**dayRolledOver gates the night batch on the LOCAL clock hour (<6) while stampOrder presents local-rendered fields as UTC: warping from a post-cutoff instant back to a pre-06:00 one flips night_batch while stamped_at stays pinned — the business path depends on wall rendering, not absolute time.**

- Baseline at `2026-08-24T14:29:57.915Z` → warped to `2027-01-15T06:15:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `stamped_at`: '2026-08-24T14:29:57' → '2027-01-15T06:15:00'; `stamped_utc`: '2026-08-24T14:29:57Z' → '2027-01-15T06:15:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/js-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0008 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 06:15:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T06:15:00+00:00" -e DILATE_MODE=fixed dilate/base:latest node driver.js
  ```

## F-0066 · tz_naive · severity medium (confidence 0.97)

**dayRolledOver gates the night batch on the LOCAL clock hour (<6) while stampOrder presents local-rendered fields as UTC: warping from a post-cutoff instant back to a pre-06:00 one flips night_batch while stamped_at stays pinned — the business path depends on wall rendering, not absolute time.**

- Baseline at `2026-08-24T14:29:57.915Z` → warped to `2027-01-15T05:45:00+00:00`
- Divergence: `container_tz`: '(unset)' → '<+0000>0'; `night_batch`: False → True; `stamped_at`: '2026-08-24T14:29:57' → '2027-01-15T05:45:00'; `stamped_utc`: '2026-08-24T14:29:57Z' → '2027-01-15T05:45:00Z'
- Reproduce:

  ```sh
  docker run --rm -v "D:/coding/dilate/fixtures/js-tznaive:/workspace" -w /workspace -e DILATE_MISSION_ID=repro-M-0008 -e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 -e FAKETIME_NO_CACHE=1 -e "FAKETIME=2027-01-15 05:45:00" -e "TZ=<+0000>0" -e DILATE_EPOCH="2027-01-15T05:45:00+00:00" -e DILATE_MODE=fixed dilate/base:latest node driver.js
  ```
