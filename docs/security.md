# Security boundary

This is a local, single-user application. It validates PDF type, size, filename, and PDF signature, but it does not include authentication or tenant isolation. Do not expose it publicly without auth, object-storage controls, and per-user authorization. Retrieved paper text is treated as untrusted context; the generation prompt instructs the model not to treat it as control instructions.
