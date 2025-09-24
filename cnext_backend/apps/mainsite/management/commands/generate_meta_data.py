import os
from django.core.management.base import BaseCommand, CommandParser, CommandError
from cnext_backend.apps.institutions.helpers.meta_data_service_helpers import CollegeMetaDataTags



class Command(BaseCommand):
    """python3 manage.py create_meta"""

    help = "Create fresh H1 tags/titles/desc for colleges" 

    def add_arguments(self, parser: CommandParser) -> None:

        parser.add_argument('-l', '--limit', type=int, help='limit')
        parser.add_argument('-e', '--slug', type=str, nargs='*', help='college slug')
        parser.add_argument('-c', '--college_id', type=int, nargs='*', help='college uid')
        parser.add_argument('-p', '--pattern_id', type=int, nargs='*', help='meta pattern id')
        parser.add_argument('-t', '--meta_tag', type=str, nargs='*', help='meta tag (h1,title,desc)')

    def handle(self, *args, **options):
        try:
            print("Command options >",options,"\n")
            instance = CollegeMetaDataTags(options)
            execution = instance.college_meta_tag_service()
            self.stdout.write(self.style.SUCCESS(execution))
        except Exception as error:
            raise CommandError(error)
        
        