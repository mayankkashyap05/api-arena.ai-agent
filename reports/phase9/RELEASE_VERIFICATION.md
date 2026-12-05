# Release verification

Built /tmp/phase9-final.zip with package-release.py; verify-release.py checks CRC, paths, every SHA-256, complete manifest coverage and exclusion of vendor/state/logs. Clean temporary extraction and Python compilation PASS. Added previously omitted owned JSON fixture spec and source revision/dirty-tree/blocked-provider metadata. This is a laboratory package; no production Arena release published. Archive rebuilt from committed source separately when needed.
