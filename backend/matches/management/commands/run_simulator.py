import asyncio
import logging

from django.core.management.base import BaseCommand

from matches.simulator import INTERVAL, make_lock, run


class Command(BaseCommand):
    help = "Run the demo match simulator forever (one ball every 2.5 s). Safe to start twice: a Redis lock lets only one run."

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=float, default=INTERVAL)

    def handle(self, *args, interval, **opts):
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        asyncio.run(run(make_lock(), interval=interval))
