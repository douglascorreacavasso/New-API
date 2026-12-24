"""Classify only fixed Docker/CCS inspect failure, never expose stderr or stdout."""
import re,subprocess
def classify_stderr(stderr,returncode):
    if returncode==0:return "metadata_returned"
    if not isinstance(stderr,(bytes,str)):return "unclassified_failure"
    text=(stderr.decode("utf-8","replace") if isinstance(stderr,bytes) else stderr).lower()[:65536]
    if re.search(r"permission denied|access is denied|access denied|acesso negado",text):return "permission_denied"
    if re.search(r"no such (container|object)|container .* not found|no such image",text):return "object_missing"
    if re.search(r"the system cannot find the file specified|cannot find the file|arquivo especificado",text) and ("pipe" in text or "npipe" in text):return "named_pipe_missing"
    if re.search(r"request returned .*\b50[0-9]\b|\b500 internal server error\b|internal server error|error response from daemon: .*server error",text):return "daemon_http_5xx"
    if re.search(r"cannot connect to the docker daemon|error during connect|failed to connect|connection refused|connection reset|cannot connect",text):return "engine_connection_failed"
    if re.search(r"context canceled|context cancelled|deadline exceeded|i/o timeout|timed out",text):return "timeout_or_cancelled"
    if re.search(r"error response from daemon",text):return "daemon_error"
    return "unclassified_failure"

