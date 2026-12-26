# Member 4 · Viva practice

**Starting questions** — Why do two storage receipts fail to prove metadata commitment? Why are receipt locations historical? How do retries avoid overwrites? Avoid counting two acknowledgements from one peer.

For each [development loop](PROGRESS.md) add three questions tied to the actual diff. Answer independently before agent feedback. Record the invariant, why this mechanism is needed, how it works, a failure trace, a neighbouring interface, one rejected alternative and what the tests do and do not prove. Link to a measured trial when available.

Keep the student's explanation separate from peer or agent feedback. Mark unclear points for another rehearsal.

## Loop 1 · Storage validation fixtures (`tests/storage/test_storage.py`)

- **Q1**: Why does `FileKey` identify stored objects by `(request_id, sha256, size)` rather than by `filename`?
  - **Student answer**: Because two clients can upload different files with the same filename. Using `request_id`, `sha256`, and `size` uniquely identifies the upload and its content, preventing accidental overwriting.
  - **Agent feedback**: Accurate. Also keeps `filename` (and potential path-traversal issues) out of the storage layer so staged/orphan uploads never collide with committed names.
- **Q2**: In `test_put_wrong_digest_rejected` and `test_put_invalid_base64_rejected`, why assert `storage.count(tmp_path) == 0` in addition to `OperationError(code="invalid")`?
  - **Student answer**: To make sure invalid files are rejected and not saved in storage. Returning an error alone is not enough; we must also ensure no invalid data is stored.
  - **Agent feedback**: Accurate. Enforces fail-closed persistence so corrupt or unverified bytes never remain on disk or get counted.
- **Q3**: Why is `test_put_repeated_identical_blob_is_idempotent` essential for retry safety in DistributedFS when a network timeout or lost `StorageAck` occurs?
  - **Student answer**: Because a network failure may cause the same upload request to be sent again. Idempotency ensures that the file is not stored twice and the system returns success again.
  - **Agent feedback**: Accurate. Re-issuing the matching `StorageAck` on retry lets the leader collect the 2-receipt threshold without creating duplicate objects (`count == 1`).

## Loop 2 · Atomic durable local storage (`src/distributedfs/storage/store.py`)

- **Q1**: Why does `_write_atomic_sync` write to a `.tmp` file, call `os.fsync()`, and then `os.replace()` instead of writing directly to `{request_id}-{sha256}.bin`?
  - **Student answer**: Writes data to `.tmp` first to avoid saving incomplete data as a final file; `os.fsync()` ensures data is saved to disk; `os.replace()` atomically moves the completed temporary file to the final `.bin` filename, preventing corrupted or incomplete files on crash.
  - **Agent feedback**: Accurate. On POSIX we also fsync the parent directory so the directory entry rename itself is durable.
- **Q2**: Why does `LocalStorage.put` use both a per-object `asyncio.Lock` and `asyncio.to_thread(...)`?
  - **Student answer**: `asyncio.Lock` prevents two concurrent requests from writing the same object at the same time; `asyncio.to_thread()` runs blocking disk operations in another thread so the event loop is not blocked.
  - **Agent feedback**: Accurate. Different objects can still progress concurrently while same-key writes are serialized.
- **Q3**: What happens if a storage node crashes while writing `.tmp`, and how does `storage.count(data_dir)` behave after restart?
  - **Student answer**: The incomplete `.tmp` file may remain in the folder, is ignored after restart, and `storage.count()` counts only `.bin` files so incomplete files are not counted as stored objects.
  - **Agent feedback**: Accurate. Because `.bin` only appears after `os.replace()`, `count` only reflects complete, verified objects.

## Loop 3 · Verified `Storage.fetch` fault paths (`tests/storage/test_storage.py`)

- **Q1**: Why must `Storage.fetch` re-compute and verify `len(data)` and `sha256` on disk bytes instead of trusting that a `.bin` file written earlier is still intact?
  - **Student answer**: Because a file can become corrupted or changed after it was saved; checking size and SHA-256 again ensures data is still correct before sending it to the client.
  - **Agent feedback**: Accurate. Prevents silent bit-rot or disk tampering from propagating to clients or repair targets.
- **Q2**: Why does `test_put_retry_detects_corrupt_existing_object` expect `OperationError(code="corrupt")` instead of silently overwriting the tampered `.bin` file or returning a `StorageAck`?
  - **Student answer**: Because an existing file has been changed or damaged; we should not assume it is valid or silently overwrite it, and returning `corrupt` identifies the problem and prevents false success.
  - **Agent feedback**: Accurate. Fails closed on integrity violations rather than masking storage corruption.
- **Q3**: How does distinguishing `missing` (404) from `corrupt` (502) in `Storage.fetch` help `Files.download` and `Files.repair` in Stage 5 and Stage 6?
  - **Student answer**: Missing (404) means the file does not exist on that node; corrupt (502) means it exists but is damaged. This helps replication identify the problem and try another healthy replica to download or repair the file.
  - **Agent feedback**: Accurate. Enables accurate fault accounting (e.g., bad hashes in E6) while falling back to healthy stores.

## Loop 4 · Placement & distinct receipt verification (`src/distributedfs/replication/placement.py`)

- **Q1**: Why do two valid `StorageAck`s from `stage_blob` still fail to prove that a file is committed and visible to clients?
  - **Student answer**: Because `StorageAck` only proves two storage nodes stored the file; it does not prove metadata was committed through `Consensus.submit`. Storage success does not mean metadata commit success.
  - **Agent feedback**: Accurate. Receipts prove staging only; visibility requires Raft quorum commitment and ordered state-machine application.
- **Q2**: Why does `stage_blob` check `ack.node == peer` in addition to deduplicating `valid_nodes` in a `set`?
  - **Student answer**: `ack.node == peer` verifies the acknowledgement came from the contacted node, while the `set` prevents counting one node multiple times. Without the equality check, a store could return an ack claiming to be another node.
  - **Agent feedback**: Accurate. Both checks together prevent spoofing and duplicate counting.
- **Q3**: If `stage_blob` succeeds on two stores (`storage-1`, `storage-3`) and then `Consensus.submit` fails or times out, what happens to the staged blobs on those two stores?
  - **Student answer**: The blobs remain on `storage-1` and `storage-3` as orphaned data—physically stored, not registered in metadata, and invisible to clients.
  - **Agent feedback**: Accurate. In DistributedFS's bounded design, orphans are retained (no distributed delete/cleanup), and retrying the same `request_id` and bytes safely re-stages/re-submits.
