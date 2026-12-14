# Project charter

DistributedFS lets a classmate publish a small file once and retrieve exactly those bytes through failures. The group must show why a successful response is trustworthy, when service stops and how each mechanism contributes.

## Three-week outcome

Deliver a reproducible demonstration on a laptop, a measured argument for the design, and four independent explanations. The approved scope covers a CLI, immutable whole files, status and logs, leader replacement, storage repair, controllable faults and concurrent clients. Every member also reviews an adjacent interface and owns one report section.

The budget is one Docker host, Python 3.12 and three weeks. We assume trusted peers, finite demonstration data, persistent volumes and a network that eventually reconnects. All share a physical failure domain. This setup cannot demonstrate survival of laptop loss.

## Boundaries

Keep a flat namespace. Exclude overwrite, deletion, chunking, version history, auth, file sharing, dashboards, dynamic membership, Kubernetes, cloud services, snapshots and automatic orphan collection. No external consensus service. No claim of Byzantine tolerance or production durability.

## Acceptance

The five live scenarios in the [test plan](TESTING_AND_DEMO.md) must be repeatable on a second laptop. Reviewers must reconcile every acknowledged create with the post-recovery catalog and checksum, see the minority refuse unsafe reads and writes, and reproduce the clock baseline. Each student must defend their own code. Follow the [submission checklist](SUBMISSION_CHECKLIST.md) before the Week 12 cutoff.
