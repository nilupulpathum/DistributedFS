# Development sequence

1. Maintainer follows [publication steps](GIT_WORKFLOW.md). Each member clones, checks their identity and creates exactly one personal branch. No shared account.
2. Follow [Docker setup](DOCKER_SETUP.md), build the image and run contract tests. Open the repository root in your agent and paste only your [matching prompt](../README.md#member-start).
3. Start with [role lock and one-loop rules](AGENT_DEVELOPMENT_PROTOCOL.md). Inspect the seeded personal plan and dependency contracts. Students own the academic code. Use fake peers only inside owned tests.
4. For a contract gap, send the current shape, counterexample, smallest fix, affected owners, compatibility and proposed test for [review](INTERFACES.md#contract-change-gate). Continue independent tasks only after a new loop is authorized.
5. Commit tested increments. Explicit approval precedes each push. Follow [Git review](GIT_WORKFLOW.md) and [integration gates](IMPLEMENTATION_PLAN.md). Run the full suite after each merge. M3 assembles the running services. The owner of a failing interface fixes it on their own branch.
6. Record measured evidence locally under ignored evidence/ by trial and commit. Include summarized results and relevant redacted extracts in the group report. Never commit private submission details.
