// Site-wide constants available to every template as `site.*`.
export default {
  repo: "sirksim/dwanou",
  // The deploying commit, threaded in by `deploy.yml` (`SITE_COMMIT_SHA:
  // ${{ github.sha }}`) so a "report an error" permalink freezes to the
  // exact commit being published, matching the issue template's own
  // "select the lines, press y" instruction. Falls back to "main" for a
  // local `bun run build`/`--serve`, where there is no single frozen
  // commit to point at.
  commitSha: process.env.SITE_COMMIT_SHA || "main",
};
