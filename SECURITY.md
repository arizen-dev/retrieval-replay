# Security and privacy

For an offline `diff`, use local captures you have permission to inspect. Work on a sanitized copy. Replace private question text, source IDs and stage names with consistent aliases across the plan and both runs. Remove credentials, personal details and source content. Keep captures, plans and output outside version control. Console output can include IDs, and a saved comparison includes the plan text.

Use synthetic data and trusted test services for endpoint comparisons. Check the service address and reader scope first. The allowlist detects unexpected IDs after retrieval. It cannot secure a service or authenticate a capture.

If you suspect a leak, stop comparisons and restrict access to the output and service logs. Use GitHub’s **Security → Report a vulnerability** on this repository. If the private form is unavailable, withhold details and request a private reporting channel. Include the version and a synthetic reproducer. Keep credentials, traces, actual IDs and personal data out of reports and issue threads. There is no guaranteed response time.
