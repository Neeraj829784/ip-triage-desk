# IP Triage Desk walkthrough

[Download the narrated demo](main-demo.mp4) · [Screenshot gallery](README.md)

**00:00** Five IP addresses in one alert. Where do you start?

**00:05** Check three sources for each address, and you have fifteen results to compare.

**00:11** I built IP Triage Desk to put those results side by side.

**00:18** Let’s start with 8.8.8.8. As each check finishes, I can see which sources have responded and what’s still pending.

**00:32** I’ve pasted eight entries. The desk explains why it skipped a duplicate, three nonpublic addresses and two invalid entries. Two remain.

**00:43** Security reports often put brackets around dots. The desk recognizes that format and restores the address.

**00:51** A batch can hold up to twenty-five public IPv4 addresses. Here we have five, and all fifteen checks are complete.

**01:04** AbuseIPDB shows hundreds of reports, yet the confidence score is zero.

**01:12** VirusTotal shows fifty-four harmless verdicts and no warnings. Thirty-eight other scanners gave no opinion.

**01:20** The desk checks the Spamhaus DROP list locally. This address falls outside the listed networks.

**01:27** When both sources agree and their findings are recent, I label the evidence corroborated. Here, one scanner flags suspicious activity while the abuse score stays at zero. That disagreement makes the evidence limited.

**01:43** In this simulation, neither provider returned usable evidence.

**01:48** I’ll filter the batch down to that one address so I can review the suspicious result.

**01:57** These results are seven minutes old. Reusing them saves another round of requests.

**02:05** All fifteen checks finished. Source coverage also tells me whether any addresses have gaps.

**02:13** The CSV keeps missing values blank. That way, I can tell them apart from measured zeros.

**02:22** On a phone, I can expand an address to read the same findings.

**02:29** All one hundred seventy-three tests passed in this run, including checks for duplicates and timeouts.

**02:37** On GitHub, I’ve included setup instructions and an example showing what happens when one provider times out.

**02:46** I’d review that conflicting result first. That’s IP Triage Desk.
