import unittest
from docker_error_class import classify_stderr
class ErrorTests(unittest.TestCase):
 def test_known_classes(self):
  for text,want in [
   ("Error response from daemon: no such container: example","object_missing"),
   ("open pipe: The system cannot find the file specified","named_pipe_missing"),
   ("Error response from daemon: permission denied","permission_denied"),
   ("Cannot connect to the Docker daemon","engine_connection_failed"),
   ("request returned 500 Internal Server Error","daemon_http_5xx"),
   ("context deadline exceeded","timeout_or_cancelled"),
   ("Error response from daemon: synthetic value SECRET","daemon_error"),
   ("unknown failure with payload SECRET","unclassified_failure")]:
   self.assertEqual(classify_stderr(text.encode(),1),want)
 def test_success(self):self.assertEqual(classify_stderr(b"anything",0),"metadata_returned")
if __name__=="__main__":unittest.main()

