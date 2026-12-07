# Contract decisions

Current implementation is homogeneous. Stable IDs are distinct from row indices; group members are stable IDs or sorted facet tuples. Canonical encoding is strict sorted-key JSON with finite coordinates, normalized signed zero, immutable little-endian arrays in memory. Fields use ordered values and explicit masks. Project commits use SQLite optimistic HEAD transactions and SHA-256 object storage. Mesh block compatibility, raw import safety, binary array encoding, field dtypes and full schema qualification remain open, not claimed as supported.
