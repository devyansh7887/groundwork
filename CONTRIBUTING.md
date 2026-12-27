# Contributing to Groundwork

Start with a reproducible bug or a confusing step. Review [open issues](https://github.com/devyansh7887/groundwork/issues) and linked changes. Check with the maintainer before taking on a large change.

1. Fork Groundwork and create a branch from the latest main. Follow the [setup instructions](README.md#run-locally).
2. For a bug, add a failing regression first. Use a minimal fixture with public or synthetic data. For documentation, confirm every command and link you change.
3. Keep the change focused. Run `make check`. UI changes should work at desktop and 390 px with keyboard navigation. Never configure a provider key just to run CI.
4. Describe the issue, expected result, actual result, tested revision and remaining risks. Include the commands you ran. Credit any borrowed code or assistance. Let the maintainer know which results came from simulations.
5. Open a PR from your fork. Wait for CI and address review comments in the same branch. Follow the [security policy](SECURITY.md) for sensitive findings.

The public browser app uses GitHub reads only. Keep server code, model weights, personal paths, third-party logs and private reports out of the static export. Changes to evaluation claims must include cohort, baseline and reproduction instructions.
