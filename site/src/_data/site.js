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
  // Canonical origin used to build each block's QR-code deep link. No
  // custom domain is attached yet (see the plan's manual Cloudflare setup
  // checklist) -- this is the namespace the project's own AKN output
  // already uses (`xmlns:dwanou="https://dwanou.ht/ns/1.0"`), kept as one
  // overridable constant rather than hard-coded at each call site.
  baseUrl: process.env.SITE_BASE_URL || "https://dwanou.ht",
};
