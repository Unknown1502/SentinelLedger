# Owner checklist

Only you can do these. Do them in this order. Deadline: **31 December 2026, 20:45 IST**. Aim to submit by midday on the 31st.

Never paste a password, token or key into a chat.

## 1. Publish (tonight or the morning of the 30th)

- [ ] Run `gh auth login` in your own terminal and sign in as the account that owns `Unknown1502/SentinelLedger`
- [ ] Choose a licence: Apache-2.0 (suggested, explicit patent grant), MIT, or none
- [ ] Approve publication. It makes the name and personal email address in the commit history public, permanently
- [ ] If GitHub refuses the push because of email privacy protection, stop and decide; do not just switch it off

After the push: check that the `verify` workflow is green. A failure must be fixed before deploying.

## 2. Confirm eligibility (before anything is submitted)

- [ ] You and every teammate are students, above the legal age of majority where you live
- [ ] At most four people, each on this entry only; names of all teammates known
- [ ] You have read the [rules](https://zyrelyx-global-ai-hackathon.devpost.com/rules)

## 3. Deploy (30 December)

- [ ] Sign in to Railway and Vercel through their own sign-in pages. A Railway trial needs no card; do not add one unless you accept charges
- [ ] Follow [DEPLOY](../deploy/DEPLOY.md) with `BENCHMARK_ENABLED=false`
- [ ] `smoke_test.py` ends with `every check passed`; record the run in [DEPLOYED_ACCEPTANCE_REPORT](../docs/DEPLOYED_ACCEPTANCE_REPORT.md)

## 4. Video (30 December)

- [ ] Follow [VIDEO_RECORDING_GUIDE](VIDEO_RECORDING_GUIDE.md), upload as public or unlisted, open the link in a private window

## 5. Submit (31 December, morning)

- [ ] Register for the hackathon on Devpost
- [ ] Copy the text from [SUBMISSION_DESCRIPTION](SUBMISSION_DESCRIPTION.md), with the three links filled in
- [ ] List every team member
- [ ] Give judges the **viewer** token only, in the private testing instructions field if there is one
- [ ] Upload the source ZIP built from the published commit, if the form asks for one
- [ ] Keep the AI-assistance disclosure
- [ ] Accept the rules yourself, submit, then open the submission page to confirm it shows as submitted

## After judging (after 9 January)

- [ ] Delete the Railway and Vercel projects, or change every demonstration token
