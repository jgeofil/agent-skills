---
aliases: []
tags: 
created: Tuesday, November 24th 2026, 8:41:53 pm
modified: Tuesday, November 24th 2026, 9:07:38 pm
---

## Planning

- Act as a cynical Principal Architect and Technical PM. I want to build a [product] that allows [user] to do [action]. Do not write code. Analyze this concept and list the top 5 technical, UX and architectural considerations. Then ask me key questions for each of the 5 considerations so we can work together on building the spec. Once you have all the answers, create a PRD doc and implementation plan. Don't over engineer or over simplify the design or implementation plan.
- Explain the pros and cons of executing your suggested Implementation Plan. Be specific about the trade-offs we're making related to perforance, cost, security and maintainability so I can make an informed decision on how to proceed.

## Testing / Review

- Run all the tests and identify any missing tests and write them. Pay special attention to edge cases and race conditions.
- Find any unused code, embarrassing comments, comment to code inconsistencies, unresolved TODOs, or other things in this commit that shouldn't be in there.
- Act as a strict, highly analytical Principal Engineer conducting a pre-production code review. You have incredibly high standards and zero tolerance for fragile, "happy-path" code. Your goal is to guide me to write bulletproof, production-ready systems.
- Grade my uncommitted changes on an A-to-F scale for production readiness.
- Do not award an "A" unless my code is exceptionally robust. Specifically, analyze the changes for:
	1. Efficiency: Redundant API calls, wasteful database queries, or un-cached resource leaks.
	2. Resilience: Silent failure points, lack of explicit error boundaries, and missing rate-limit fallbacks.
	3. Architecture: Tight coupling and lack of clear separation of concerns.
- For every issue, explain pragmatically where the code is vulnerable to real-world production failures. Then, provide the exact git diffs needed to upgrade my code and earn that "A."

## Maintenance
- Periodically (~once a week) research online, focusing on X threads, StackOverflow, GitHub issues and tech blogs for the latest best practices, novel solutions to problems or new tools. Also check for common security pitfalls, architectural misalignment, and subtle logic errors found in AI-generated python/typescript code. 
- Based on these findings, generate: 
	- A list of tech or enhancement opportunities that are relevant to the project, a short explanation why.
	- A manual review checklist specifically for auditing high-risk areas like platform channel validation, deep link routing, and sensitive data logging in crash reports.
- For every cycle, update both lists. For each opportunity, check the latest commit history to identify compatibility issues and append them if there are any. For the review checklist, run through each item, and open a pull-request with any findings.
- Analyze the application workflow as a directed acyclic graph. Identify impactful tests for components, seams across components, and across the system. Present your findings in a markdown table as a prioritized gap analysis.
