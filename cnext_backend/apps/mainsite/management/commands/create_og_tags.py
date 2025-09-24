from django.core.management.base import BaseCommand, CommandError
from cnext_backend.services.og_tags_service import ogTagsService


class Command(BaseCommand):

    def add_arguments(self, parser):
        parser.add_argument('--college')

    def handle(self, *args, **options):
        college = int(options['college']) if options['college'] else None
        obj = ogTagsService(college)
        obj.createOgTags()
        self.stdout.write(self.style.SUCCESS('Successfully run'))