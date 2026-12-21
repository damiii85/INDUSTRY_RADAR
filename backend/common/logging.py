"""Keep OAuth authorization codes and state out of development request logs."""

import logging
import re


class RedactSocialCallback(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        record.msg = re.sub(
            r'(/api/accounts/(?:google|kakao)/callback/)\?[^\s"\']*',
            r'\1?[redacted]', message,
        )
        record.args = ()
        return True
