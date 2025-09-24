import pytz
import json
from datetime import datetime
from users.models import AuthorProfile
from institutions.models import CollegeSubmenuMaster, CollegeSubmenuData
from seo.models import UrlAlias
from django.conf import settings
from django.core.cache import cache

def convert_gmt_to_ist_time(utc_date_time):
    """
    Converts a UTC datetime to IST (Indian Standard Time) and formats it as 'DD MMM, YYYY'.

    Args:
        utc_date_time (datetime): The UTC datetime object to be converted.

    Returns:
        str: The formatted IST date.
    """
    return utc_date_time.astimezone(pytz.timezone('Asia/Kolkata')).date().strftime('%d %b, %Y')

def convert_gmt_to_ist_date_time(utc_date_time):
    """
    Converts a UTC datetime (string or object) to IST (Indian Standard Time) with full timestamp.

    Args:
        utc_date_time (str or datetime): The UTC datetime object or string.
                                        Accepted formats:
                                        - 'Feb 28, 2025 05:30 PM' (e.g., '%b %d, %Y %I:%M %p')
                                        - ISO format string (e.g., '2025-02-28T17:30:00')

    Returns:
        str: The formatted IST datetime as 'Feb 28, 2025 05:30 PM'.

    Raises:
        ValueError: If the input string is not in a valid datetime format.
    """
    # If input is a string, try parsing it in different formats
    if isinstance(utc_date_time, str):
        try:
            # Try to parse the format 'Feb 28, 2025 05:30 PM'
            utc_date_time = datetime.strptime(utc_date_time, '%b %d, %Y %I:%M %p')
        except ValueError:
            try:
                # Try ISO format conversion (e.g., '2025-02-28T17:30:00')
                utc_date_time = datetime.fromisoformat(utc_date_time)
            except ValueError:
                raise ValueError("The input string is not in a valid datetime format (expected: 'Feb 28, 2025 05:30 PM' or ISO format).")

    # Ensure the datetime object is timezone-aware (convert to UTC if naive)
    if utc_date_time.tzinfo is None:
        utc_date_time = pytz.utc.localize(utc_date_time)

    # Convert to IST (Indian Standard Time) and return formatted string
    return utc_date_time.astimezone(pytz.timezone('Asia/Kolkata')).strftime('%b %d, %Y %I:%M %p')


def get_college_submenu_updates(college_id=None, submenu_name=None, cache_burst=None, show_author=None):
    """
    Fetches the latest update details for submenus of a given college.
    
    Args:
        college_id (int, optional): The ID of the college for which submenu details are fetched.
        submenu_name (str, optional): A specific submenu name to filter the results.
        cache_burst (bool, optional): Whether to force a cache refresh.

    Returns:
        dict: A dictionary containing submenu update details, including:
                - last_updated_by (int or None): ID of the last editor.
                - last_updated_at (str or None): Timestamp of the last update in IST.
                - author_id (int or None): Author's user ID.
                - author_name (str or None): Name of the last editor.
                - author_url (str or None): Profile URL of the last editor.
                - author_image (str or None): Profile image URL of the last editor.
                - submenu_name (str or None): Name of the submenu.
    """

    # Fetch active submenus from CollegeSubmenuMaster
    submenu_master = CollegeSubmenuMaster.objects.filter(status=1).values('id', 'name')

    # If a specific submenu name is provided, filter it
    if submenu_name:
        submenu_master = submenu_master.filter(name=submenu_name)

    # Initialize submenu data dictionary with default values
    submenu_data_dict = {
        sub['name']: {
            'last_updated_by': None,
            'last_updated_at': None,
            'author_id': None,
            'author_name': None,
            'author_url': None,
            'author_image': None,
            'submenu_name': None,
            } for sub in submenu_master}

    if show_author :
        # Fetch submenu data for the given college, filtering by active submenus
        college_submenu = CollegeSubmenuData.objects.select_related('submenu').filter(
            college_id=college_id, submenu__status=1
        ).values(
            'college_id', 'submenu_id', 'submenu__name', 'data'
        ).order_by('-updated_at')

        # If submenu_name is provided, further filter the queryset
        if submenu_name:
            college_submenu = college_submenu.filter(submenu__name=submenu_name)

        # try:
        #     # Process the most recent submenu data entry
        #     if college_submenu and college_submenu[0]:
        #         sanitized_data = college_submenu[0].get('data').replace("'", '"')
        #         data_dict = json.loads(sanitized_data)

        #         # Update 'overview' submenu details
        #         submenu_data_dict['overview'].update({
        #             "last_updated_by": data_dict.get('s1', {}).get('last_updated_by'),
        #             # "last_updated_at": convert_gmt_to_ist_date_time(data_dict.get('s1', {}).get('last_updated_at')),
        #             "last_updated_at": str(data_dict.get('s1', {}).get('last_updated_at')),
        #             "submenu_name": 'overview',
        #         })

        #         # Fetch author details if 'last_updated_by' is present
        #         submenu_data_dict['overview'].update(
        #             get_author_details(cache_burst, data_dict.get('s1', {}).get('last_updated_by'))
        #         )

        # except (json.JSONDecodeError, IndexError):
        #     # Handle errors if JSON parsing fails or the queryset is empty
        #     return submenu_data_dict

        # Iterate through submenu data to extract relevant details
        for menu in college_submenu:
            # Skip 'overview' as it was handled separately
            # if menu.get('submenu__name') == 'overview' or not menu.get('data'):
            #     continue

            # Convert data field to JSON safely
            sanitized_data = menu.get('data').replace("'", '"')
            data_dict = json.loads(sanitized_data)

            # Extract update details
            updated_by = data_dict.get('s1', {}).get("last_updated_by")
            # updated_at = convert_gmt_to_ist_date_time(data_dict.get('s1', {}).get("last_updated_at")) if updated_by else None
            updated_at = data_dict.get('s1', {}).get("last_updated_at") 

            # Update submenu information
            submenu_data_dict[menu.get('submenu__name')].update({
                'last_updated_by': updated_by or 0,
                'last_updated_at': updated_at,
                "submenu_name": menu.get('submenu__name'),
            })

            submenu_data_dict[menu.get('submenu__name')].update(get_author_details(cache_burst, updated_by))

    return submenu_data_dict

def get_author_details(cache_burst, author_id):
    """
    Retrieves author details for a given author ID, using caching for performance optimization.
    
    Args:
        cache_burst (bool): Whether to force refresh the cache.
        author_id (int): The ID of the author.

    Returns:
        dict: A dictionary containing author details:
                - author_id (int): The ID of the author.
                - author_name (str): The name of the author or "Team Careers360" if not found.
                - author_url (str): The profile URL of the author.
                - author_image (str or None): The profile image URL of the author.
    """
    # Define cache key for author details
    cache_key = f"author_detail__{author_id}"

    # If cache_burst is True, clear the cache for fresh data
    if cache_burst:
        cache.delete(cache_key)

    # Check if the details exist in cache, return cached data if available
    cached_data = cache.get(cache_key)
    if cached_data:
        return cached_data

    # Default author data (fallback in case author details are not found)
    author_data_dict = {
        'author_id': author_id,
        'author_name': "Team Careers360",
        'author_url': f"https://www{settings.SESSION_DOMAIN_NAME}/author/team-careers360",
        'author_image': None
    }

    # Query the AuthorProfile table to fetch details of the given author ID
    author_profile = AuthorProfile.objects.filter(user_id=author_id, status=1).first()
    
    if author_profile:
        # Fetch the author's alias (URL slug) from UrlAlias model
        author_alias = UrlAlias.objects.filter(source=f"author/{author_profile.id}").values_list('alias', flat=True).first()

        if author_alias:
            # Map domain values to their corresponding subdomains
            domain_map = {1: "www", 2: "news", 3: "hindinews"}
            domain = domain_map.get(author_profile.domain, "www")

            # Construct author profile URL dynamically
            author_data_dict['author_url'] = f"https://{domain}{settings.SESSION_DOMAIN_NAME}/{author_alias}"

        # Update author details from database
        author_data_dict['author_name'] = author_profile.user.name
        author_data_dict['author_image'] = f"{settings.CAREERS_BASE_IMAGES_URL}{author_profile.profile_image}"
    else:
        # Log a warning if no author profile is found
        print(f"Warning: No AuthorProfile found for author_id {author_id}")
        author_data_dict['author_id'] = 138 # Teamcareers360 author id = author/138

    # Store the author details in cache for faster retrieval
    cache.set(cache_key, author_data_dict, 86000)
    
    return author_data_dict



def get_college_submenu_author_data(college_id=None, submenu_name=None, cache_burst=None, show_author=None):

    cache_key = f'college_submenu_author_data_{college_id}'
    cached_data = cache.get(cache_key)
    if cached_data and not cache_burst:
        return cached_data
    
    submenu_data_filter = {"status": 1}
    if submenu_name:
        submenu_data_filter['name'] = submenu_name

    master_submenu_name = dict(CollegeSubmenuMaster.objects.filter(**submenu_data_filter).values_list('id', 'name'))

    submenu_data_dict = {
        submenu_name_: {
            'last_updated_by': None,
            'last_updated_at': None,
            'author_id': None,
            'author_name': None,
            'author_url': None,
            'author_image': None,
            'submenu_name': None,
            } for _, submenu_name_ in master_submenu_name.items()}

    domain_map = {1: "www", 2: "news", 3: "hindinews"}

    if show_author :
        college_submenu_filter = {'college_id': college_id}

        if submenu_name:
            submenu_id = master_submenu_name.get(submenu_name)
            college_submenu_filter['submenu_id'] =  submenu_id

        college_submenu = CollegeSubmenuData.objects.select_related('submenu').filter(**college_submenu_filter).values('college_id', 'submenu_id', 'data').order_by('-updated_at')
        if submenu_name:
            college_submenu = college_submenu.filter(submenu__name=submenu_name)

        author_uids = set()
        for menu in college_submenu:
            sanitized_data = menu.get('data').replace("'", '"')
            data_dict = json.loads(sanitized_data)
            menu['data_dict'] = data_dict
            updated_by = data_dict.get('s1', {}).get("last_updated_by")
            if updated_by:
                author_uids.add(updated_by)

        author_profiles = AuthorProfile.objects.filter(user_id__in=author_uids, status=1).values('id', 'user_id', 'profile_image', 'domain', 'user__name')
        author_profile_mapping = {}
        author_sources = set()
        for author in author_profiles:
            author_sources.add(f"author/{author['id']}")
            author_profile_mapping[author['user_id']] = author

        author_alias_mapping = dict(UrlAlias.objects.filter(source__in=author_sources).values_list('source', 'alias'))

        for menu in college_submenu:

            data_dict = menu.get('data_dict', {})
            updated_by = data_dict.get('s1', {}).get("last_updated_by")
            updated_at = data_dict.get('s1', {}).get("last_updated_at") 
            submenu_name =  master_submenu_name.get(menu.get('submenu_id'))

            if not submenu_data_dict.get(submenu_name):
                continue

            submenu_data_dict[submenu_name].update({
                'last_updated_by': updated_by or 0,
                'last_updated_at': updated_at,
                "submenu_name": submenu_name,
            })

            author_details = {
                    'author_id': 138,
                    'author_name': "Team Careers360",
                    'author_url': f"https://www{settings.SESSION_DOMAIN_NAME}/author/team-careers360",
                    'author_image': None
                }
            author_profile = author_profile_mapping.get(updated_by)

            if author_profile:
                author_details['author_id'] = updated_by
                author_details['author_name'] = author_profile['user__name']
                author_details['author_image'] = f"{settings.CAREERS_BASE_IMAGES_URL}{author_profile['profile_image']}"
                author_alias = author_alias_mapping.get(f"author/{author_profile['id']}")
                if author_alias:
                    domain = domain_map.get(author_profile['domain'], "www")
                    author_details['author_url'] = f"https://{domain}{settings.SESSION_DOMAIN_NAME}/{author_alias}"
            submenu_data_dict[submenu_name].update(author_details)
    cache.set(cache_key, submenu_data_dict, 14400)
    return submenu_data_dict

