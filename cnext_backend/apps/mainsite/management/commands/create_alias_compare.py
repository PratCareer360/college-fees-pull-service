from django.db import transaction, DatabaseError, IntegrityError, connection
from django.utils import timezone
from django.core.management.base import BaseCommand
from institutions.models import College
from seo.models import UrlAlias, UrlMetaPatterns, MetaTags as MetaTag
from institutions.models import SocialMediaGallary  # Adjust if needed
import re


def custom_college_slugify(text):
    """Custom slugify function to handle special characters in college names."""
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"&", "", text)
    from django.utils.text import slugify
    result = slugify(text)
    return re.sub(r"-+", "-", result)


class Command(BaseCommand):
    help = 'Creates UrlAlias and MetaTag for eligible college compare pages'

    def handle(self, *args, **kwargs):
        college_table = College._meta.db_table

        query = f"""
     

        WITH 
        -- Step 1: Get base comparison data (matching: CollegeCompare.objects.filter(college_1=college_id))  
        base_comparisons AS (
            SELECT 
                college_1 AS initial_college_id,
                college_2, college_3, college_4,
                course_1
            FROM college_compare_data
            WHERE college_1 IS NOT NULL
        ),

        -- Step 2: Union compared colleges (matching Python union logic)
        compared_colleges_union AS (
            SELECT initial_college_id, college_2 AS compared_college_id, 'college_2' as source FROM base_comparisons WHERE college_2 IS NOT NULL
            UNION ALL
            SELECT initial_college_id, college_3 AS compared_college_id, 'college_3' as source FROM base_comparisons WHERE college_3 IS NOT NULL  
            UNION ALL
            SELECT initial_college_id, college_4 AS compared_college_id, 'college_4' as source FROM base_comparisons WHERE college_4 IS NOT NULL
        ),

        -- Step 3: Count and sort (matching: sorted(final_list, key=lambda k: k[0]))
        college_counts_pre_group AS (
            SELECT 
                initial_college_id,
                compared_college_id,
                COUNT(*) as count_per_source
            FROM compared_colleges_union
            GROUP BY initial_college_id, compared_college_id
            ORDER BY initial_college_id, compared_college_id
        ),

        -- Step 4: Group and sum (matching Python groupby logic)
        college_counts_final AS (
            SELECT 
                initial_college_id,
                compared_college_id,
                SUM(count_per_source) as total_comparisons
            FROM college_counts_pre_group
            GROUP BY initial_college_id, compared_college_id
        ),

        -- Step 5: Filter published colleges only
        published_colleges_filtered AS (
            SELECT 
                ccf.initial_college_id,
                ccf.compared_college_id,
                ccf.total_comparisons
            FROM college_counts_final ccf
            INNER JOIN {college_table} c ON ccf.compared_college_id = c.id
            WHERE c.published = 'published'
        ),

        -- Step 6: Sort by count DESC (matching: sorted(colleges, key=lambda k: k[1], reverse=True))
        colleges_ranked AS (
            SELECT 
                *,
                ROW_NUMBER() OVER (PARTITION BY initial_college_id ORDER BY total_comparisons DESC, compared_college_id ASC) as college_rank
            FROM published_colleges_filtered
        ),

        -- Step 7: Course analysis (matching: courses = colleges_compared.filter(course_1__isnull=False))
        course_counts AS (
            SELECT 
                college_1 AS initial_college_id,
                course_1,
                COUNT(*) as course_comparison_count
            FROM college_compare_data
            WHERE college_1 IS NOT NULL 
            AND course_1 IS NOT NULL
            GROUP BY college_1, course_1
        ),

        -- Step 8: Get course details with intake
        course_details_with_intake AS (
            SELECT 
                cc.initial_college_id,
                cc.course_1,
                cc.course_comparison_count,
                COALESCE(ccs.approved_intake, 0) as approved_intake,
                ccs.course_name, ccs.branch_id, ccs.degree_domain, 
                ccs.degree_id, ccs.study_mode, ccs.level
            FROM course_counts cc
            INNER JOIN colleges_courses ccs ON cc.course_1 = ccs.id
            # WHERE ccs.published = 'published'
        ),

        -- Step 9: Find top course (matching Python: sorted by count DESC, intake DESC, take first)
        top_course_per_college AS (
            SELECT 
                *,
                ROW_NUMBER() OVER (
                    PARTITION BY initial_college_id 
                    ORDER BY course_comparison_count DESC, approved_intake DESC
                ) as course_rank
            FROM course_details_with_intake
        ),

        -- Step 10: Find colleges with matching courses for the top course
        colleges_with_matching_courses AS (
            SELECT DISTINCT
                cr.initial_college_id,
                cr.compared_college_id,
                cr.total_comparisons,
                cr.college_rank,
                tpc.course_1 as top_course_id,
                tpc.course_name as top_course_name
            FROM colleges_ranked cr
            INNER JOIN top_course_per_college tpc ON cr.initial_college_id = tpc.initial_college_id AND tpc.course_rank = 1
            WHERE EXISTS (
                SELECT 1
                FROM colleges_courses cc
                WHERE cc.college_id = cr.compared_college_id
                AND cc.published = 'published'
                AND cc.branch_id = tpc.branch_id
                AND cc.degree_domain = tpc.degree_domain
                AND cc.degree_id = tpc.degree_id
                AND cc.study_mode = tpc.study_mode
                AND cc.level = tpc.level
            )
            AND cr.compared_college_id != cr.initial_college_id -- Exclude self-comparison
        ),


        top_colleges_limited AS (
            SELECT 
                initial_college_id,
                compared_college_id
            FROM colleges_with_matching_courses
            WHERE college_rank <= 10
        ),


        colleges_with_valid_data AS (
            SELECT 
                initial_college_id,
                COUNT(DISTINCT compared_college_id) as valid_comparison_count
            FROM top_colleges_limited
            GROUP BY initial_college_id
            HAVING COUNT(DISTINCT compared_college_id) >=5
        ),

        -- Step 13: Also check that the college has course data (matching Python: if courses:)
        colleges_with_courses AS (
            SELECT DISTINCT
                cwvd.initial_college_id,
                cwvd.valid_comparison_count
            FROM colleges_with_valid_data cwvd
            INNER JOIN course_counts cc ON cwvd.initial_college_id = cc.initial_college_id
        )

        SELECT DISTINCT
            cwc.initial_college_id AS id,
            c.name AS name,
            c.short_name AS short_name,
            c.type_of_entity,
            cwc.valid_comparison_count
        FROM colleges_with_courses cwc
        INNER JOIN {college_table} c ON cwc.initial_college_id = c.id
        WHERE c.published = 'published'
        ORDER BY id;
        """

        try:
            # Set lower lock wait timeout
            with connection.cursor() as cursor:
                cursor.execute("SET innodb_lock_wait_timeout = 5;")
                cursor.execute("SET SESSION MAX_EXECUTION_TIME=120000;")

            self.stdout.write(self.style.SUCCESS("Starting alias creation..."))

            results = College.objects.raw(query)
            meta_pattern = UrlMetaPatterns.objects.get(type='compare')
            timestamp = int(timezone.now().timestamp())

            created_count = 0
            existing_count = 0

            for result in results:
                try:
                    with transaction.atomic():
                        source = f"college/{result.id}/compare"
                        alias_type = "university" if result.type_of_entity == 1 else "colleges"
                        slugified_name = custom_college_slugify(result.name)
                        alias = f"{alias_type}/{slugified_name}/compare"
                        h1tag = f"Compare {result.short_name or result.name}: Ranking, Fees, Courses, Placement & Reviews"

                        existing_alias = UrlAlias.objects.filter(source=source).first()

                        if existing_alias:
                            if existing_alias.status == 2 and existing_alias.status_code != 200:
                                with connection.cursor() as cursor:
                                    cursor.execute(
                                        "UPDATE base_url_alias SET status = %s, status_code = %s WHERE id = %s",
                                        [1, 200, existing_alias.id]
                                    )
                                self.stdout.write(self.style.SUCCESS(
                                    f"Updated status and status_code for existing alias: {source}"
                                ))
                            else:
                                self.stdout.write(self.style.WARNING(
                                    f"Alias already exists for source: {source}"
                                ))
                            existing_count += 1
                            continue

                        created_alias = UrlAlias.objects.create(
                            url_meta_pattern_id=meta_pattern.id,
                            source=source,
                            alias=alias,
                            created=timestamp,
                            updated=timestamp,
                            created_by=1,
                            updated_by=1,
                            status=1,
                            facet_flag=0,
                            push_to_sitemap=1,
                            h1_tag=h1tag,
                            status_code=200,
                            domain=18,
                        )

                        logo = SocialMediaGallary.objects.filter(
                            college_id=result.id,
                            logo__isnull=False
                        ).values_list('logo', flat=True).first()

                        image_url = (
                            f"https://cache.careers360.mobi/media/{logo}"
                            if logo else
                            "https://cache.careers360.mobi/media/colleges/social-media/logo/default_college_logo.jpg"
                        )

                        college_name_display = result.short_name or result.name

                        title = f"Compare {college_name_display} with Other Colleges on Fees, Placement, Cutoff and Reviews"
                        description = (
                            f"Compare {college_name_display} with other colleges on their fees, courses offered, "
                            f"placements, cutoff, ranking, and other details. Download free information on admission "
                            f"details, placement report, eligibility criteria, etc."
                        )
                        full_url = f"https://www.careers360.com/{alias}"

                        MetaTag.objects.create(
                            domain_id=18,
                            page_url=created_alias.id,
                            title=title,
                            meta_desc=description,
                            meta_abstract=None,
                            meta_robots=1,
                            meta_generator=None,
                            meta_keywords=None,
                            meta_og_title=title,
                            meta_og_type="website",
                            meta_og_locale="en_US",
                            meta_og_site_name="Careers360",
                            meta_og_image_width="1200",
                            meta_og_image_height="630",
                            meta_og_description=description,
                            meta_og_url=full_url,
                            meta_og_image=image_url,
                            created=timestamp,
                            updated=timestamp,
                            created_by=1,
                            updated_by=1,
                            status=1,
                            twitter_card="summary_large_image",
                            twitter_title=title,
                            twitter_desc=description,
                            twitter_url=full_url,
                            twitter_image=image_url,
                            twitter_image_width="1200",
                            twitter_image_height="630",
                        )

                        created_count += 1
                        self.stdout.write(self.style.SUCCESS(f"Created alias and meta for: {alias}"))

                except (DatabaseError, IntegrityError) as e:
                    self.stdout.write(self.style.ERROR(f"Database error for college {result.id}: {e}"))
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"Unexpected error for college {result.id}: {e}"))

            self.stdout.write(self.style.SUCCESS(
                f"Finished! Created {created_count} new aliases. Skipped/Updated {existing_count} existing."
            ))

        except UrlMetaPatterns.DoesNotExist:
            self.stdout.write(self.style.ERROR("UrlMetaPatterns with type 'compare' does not exist."))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Unexpected top-level error: {e}"))
