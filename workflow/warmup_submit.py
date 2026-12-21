
#!/usr/bin/env python3

import copy
import sys

import flux.job
from flux.cli.submit import SubmitCmd


class WarmupCmd(SubmitCmd):

    def __init__(self):
        super().__init__(
            "warmup",
            description="Submit one warm-up job and wait for completion.",
        )

        self.jobid = None
        self.error = None

    def submit_cb(self, future):
        try:
            self.jobid = future.get_id()
        except Exception as exc:
            self.error = exc
            self.exitcode = 1

    def main(self, args):

        # Same jobspec construction as timed_submit.py.
        xargs = copy.copy(args)
        jobspec = self.jobspec_create(xargs)

        # Make the job waitable.
        jobspec.setattr("system.waitable", True)

        # Same asynchronous submission as timed_submit.py.
        self.submit_async(
            xargs,
            jobspec,
        ).then(
            self.submit_cb,
        )

        self.flux_handle.reactor_run()

        if self.error is not None:
            print(
                f"ERROR: Warm-up submission failed: {self.error}",
                file=sys.stderr,
            )
            self.exitcode = 1
            return

        if self.jobid is None:
            print("ERROR: No warm-up job ID returned", file=sys.stderr)
            self.exitcode = 1
            return

        print(f"Warm-up submitted: {self.jobid}", flush=True)

        # Wait for the submitted job to complete.
        try:
            result = flux.job.wait(
                self.flux_handle,
                self.jobid,
            )

            if not result.success:
                print(
                    f"ERROR: Warm-up job {self.jobid} failed: "
                    f"{result.errstr}",
                    file=sys.stderr,
                )
                self.exitcode = 1
                return

        except Exception as exc:
            print(
                f"ERROR: Waiting for warm-up job failed: {exc}",
                file=sys.stderr,
            )
            self.exitcode = 1
            return

        print(
            f"Warm-up completed successfully: {self.jobid}",
            flush=True,
        )


if __name__ == "__main__":
    WarmupCmd().run_command()
