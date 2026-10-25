select fuente, snapshot, archivo, sha256 from {{ source('manifests', 'bronze_manifest') }}
