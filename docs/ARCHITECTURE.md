# Dilate System Architecture 🏛️

Dilate couples semantic hypothesis generation with sandboxed virtual time manipulation to detect and prove temporal regressions.

```
+-------------------------------------------------------------------------+
|                            TrueForge Harness                            |
|             (Subagent Context Management & Human Approval Gates)        |
+-------------------------------------------------------------------------+
       |                  |                    |                  |
   [ Scout ]    -->  [ Cartographer ] -->  [ Warper ]    -->  [ Reducer ]
  (AST Parser)      (Semantic Bounds)     (Clock Warp)       (Proof Delta)
                                               |
                                    [ Dilate Clock FastMCP ]
                                    - libfaketime (OS layer)
                                    - sitecustomize.py (Python)
                                    - js_require.js (Node.js)
```

## Core Tenets
1. **No Finding Without Executed Proof:** Static alerts stay in ledger rows; only executed behavioral divergence is reported.
2. **Deterministic Time-Travel:** Virtual time is controlled at both libc and runtime levels.
3. **Strict Human Gate:** Autonomous exploration, gated external actions.
