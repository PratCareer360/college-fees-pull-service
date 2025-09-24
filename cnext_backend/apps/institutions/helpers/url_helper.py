from seo.models import UrlAlias

def exam_url(exam_id, domain_name=None):
    link=None
    if exam_id:
        link = UrlAlias.objects.filter(source=f'exam/{exam_id}').values('alias')
    if domain_name and link:
        redirection_link = f"https://{domain_name}/{link[0].get('alias')}"
        return redirection_link
    return link

def course_url(course_id, college_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'college/{college_id}/course/{course_id}')
        if 'courses-certifications' in alias:
            url = f'https://www.careers360.com/{alias}'
        else:
            url = f'{alias}'
    except Exception as e:
        return None
    return url
    

def certificate_url(course_id, college_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'college/{college_id}/certificate/{course_id}')
        # if 'courses-certifications' in alias:
        #     url = f'https://www.careers360.com/{alias}'
        # else:
        url = f'{alias}'
    except Exception as e:
        return None
    return url


def college_url(college_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'college/{college_id}')
        url = f'{alias}'
    except Exception as e:
        return None
    return url

def child_page_url(college_id, page):
    alias = UrlAlias.objects.filter(source=f"college/{college_id}/{page}",status=1).values_list("alias",flat=True)
    if alias:
        url = f'{alias[0]}'
    else:
        return None
    return url

def article_url(article_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'article/{article_id}')
        url = f'https://www.careers360.com/{alias}'
    except Exception as e:
        return None
    return url

def career_url(career_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'career/{career_id}')
        url = f'https://www.careers360.com/{alias}'
    except Exception as e:
        return None
    return url

def degree_url(degree_id, college_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'college/{college_id}/courses/stream=&degree={degree_id}&study_mode=')
        url = f'{alias}'
    except Exception as e:
        return None
    return url

def domain_url(domain_id, college_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'college/{college_id}/courses/stream={domain_id}&degree=&study_mode=')
        url = f'{alias}'
    except Exception as e:
        return None
    return url

def study_mode_url(study_mode, college_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'college/{college_id}/courses/stream=&degree=&study_mode={study_mode}')
        url = f'{alias}'
    except Exception as e:
        return None
    return url

def question_url(question_id):
    try:
        alias = UrlAlias.objects.values_list('alias',flat=True).get(source=f'qna/question/{question_id}')
        url = f'https://www.careers360.com/{alias}'
    except Exception as e:
        return None
    return url

def ebook_url(ebook_id, domain_name=None):
    link = UrlAlias.objects.filter(source=f'ebook/{ebook_id}').values('alias')
    if domain_name and link:
        redirection_link = f"https://{domain_name}/{link[0].get('alias')}"
        return redirection_link
    return link

def url_from_user_id(user_id):
    url = f'https://www.careers360.com/user/{user_id}'
    return url