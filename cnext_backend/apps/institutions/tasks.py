from cnext_backend.services.task_service import TaskService
from institutions.helpers.elastic_helpers import CollegeFeeOverviewCachingHelper
from institutions.helpers.fee_content_helper import CollegeFees
from celery import shared_task
from django.db import transaction
import logging
logger = logging.getLogger(__name__)
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.conf import settings
from django.core.cache import cache

def send_download_brochure_email(self, college_id, course_id, **kwargs):
	task_service  = TaskService()
	task_service.task_download_brochure_email(college_id=college_id, course_id=course_id, **kwargs)

def send_enquire_brochure_email(self, college_id, course_id, **kwargs):
	task_service  = TaskService()
	task_service.task_enquire_cta_brochure_email(college_id=college_id,course_id=course_id, **kwargs)

def send_certification_brochure_email(self, course_id, user_id):
	task_service = TaskService()
	task_service.task_certification_cta_brochure_email(course_id=course_id,user_id=user_id)

def send_fee_structure_cta_pdf_email(self, course_id, college_id, user_id):
	task_service = TaskService()
	task_service.task_fee_structure_cta_email_pdf(course_id=course_id, user_id=user_id, college_id=college_id)

def send_course_list_cta_email_pdf(self, user_id, college_id, child_page):
	task_service = TaskService()
	task_service.task_course_list_cta_email_pdf(college_id=college_id, child_page=child_page, user_id=user_id)

def send_college_list_cta_email_pdf(self, user_id, college_id):
	task_service = TaskService()
	task_service.task_college_list_cta_email_pdf(user_id=user_id, college_id=college_id)

def send_admission_donwload_cta_email_pdf(self, user_id, college_id, course_id):
	task_service = TaskService()
	task_service.task_admission_donwload_cta_email_pdf(user_id=user_id, college_id=college_id, course_id=course_id)


def send_placement_report_cta_pdf_email(self, course_id, college_id, user_id):	
	task_service = TaskService()
	task_service.task_placement_report_cta_email_pdf(course_id=course_id,user_id=user_id,college_id=college_id)

def send_cutoff_cta_pdf_email(self, college_id, user_id):	
	task_service = TaskService()
	task_service.task_cutoff_cta_pdf_email(user_id=user_id,college_id=college_id)

def send_college_contact_details_cta_email(self, college_id, user_id, child_page):
	task_service=TaskService()
	task_service.task_college_contact_detail_cta_email(user_id=user_id,college_id=college_id,child_page=child_page)

def send_college_contact_details_cta_email(self, college_id, user_id, child_page):
	task_service=TaskService()
	task_service.task_college_contact_detail_cta_email(user_id=user_id,college_id=college_id,child_page=child_page)

def get_batch_processing_key(batch_id):
    return f"fees_batch_processing:{batch_id}"

def get_college_processed_key(college_id):
    return f"fees_college_processed:{college_id}"


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=5, 
             acks_late=True, reject_on_worker_lost=True)
def update_college_fees_data_func(self, college_id):
    """
    ACTUAL FEE PROCESSING - consumed by college-fees-process-pull-service
    """
    try:
        logger.info(f"[FEE-PROCESSOR] Starting ACTUAL fee processing for College ID {college_id}")
        
        # Clear cache
        cache.delete(get_college_processed_key(college_id))
        
        # Process the main college
        logger.info(f"[FEE-PROCESSOR] Processing main college {college_id}")
        
        try:
            # Database operations
            with transaction.atomic():
                from institutions.helpers.fee_db_helpers import FeeOverviewDetails
                db_helper = FeeOverviewDetails(college_ids=[college_id])
                db_helper.process_college()
            
            # Fee content processing
            with transaction.atomic():
                from institutions.helpers.fee_content_helper import CollegeFees
                helper = CollegeFees(college_ids=[college_id])
                result = helper.handle(college_ids=True)
            
            # Mark as processed
            cache.set(get_college_processed_key(college_id), "processed", timeout=86400)
            logger.info(f"[FEE-PROCESSOR] Main college {college_id} processed successfully")
            
        except Exception as e:
            logger.error(f"[FEE-PROCESSOR] Error processing main College {college_id}: {e}", exc_info=True)
            raise self.retry(exc=e)

        # Find and process related colleges
        try:
            from institutions.helpers.elastic_helpers import CollegeFeeOverviewCachingHelper
            fee_overview = CollegeFeeOverviewCachingHelper()
            comparison_data = fee_overview._find_colleges_in_compare(college_id)
            
            related_college_ids = set()
            def extract_id(s):
                return int(s.split("__")[-1])
                
            for hit in comparison_data.get("hits", {}).get("hits", []):
                related_college_ids.add(extract_id(hit["_id"]))
            
            related_college_ids.discard(college_id)
            
            if not related_college_ids:
                logger.info(f"[FEE-PROCESSOR] No related colleges found for College ID {college_id}")
                return {
                    "success": True,
                    "service": "college-fees-process-pull-service",
                    "college_id": college_id,
                    "related_colleges_count": 0
                }

            college_ids_list = list(related_college_ids)
            logger.info(f"[FEE-PROCESSOR] Found {len(college_ids_list)} related colleges: {college_ids_list}")

            # Process in batches
            batch_size = 2
            batches = [college_ids_list[i:i + batch_size] for i in range(0, len(college_ids_list), batch_size)]
            
            # Clear cache for related colleges
            for cid in college_ids_list:
                cache.delete(get_college_processed_key(cid))
                
            # Dispatch batch tasks
            for i, batch in enumerate(batches, 1):
                logger.info(f"[FEE-PROCESSOR] Dispatching batch {i}/{len(batches)}: {batch}")
                process_related_colleges_batch.apply_async(args=[batch])
                
            return {
                "success": True,
                "service": "college-fees-process-pull-service",
                "college_id": college_id,
                "related_colleges_count": len(college_ids_list),
                "batches_count": len(batches)
            }
            
        except Exception as e:
            logger.error(f"[FEE-PROCESSOR] Error processing related colleges for {college_id}: {e}")
            return {
                "success": True,
                "service": "college-fees-process-pull-service", 
                "college_id": college_id,
                "error": f"Main college processed but related colleges failed: {str(e)}"
            }

    except Exception as e:
        logger.error(f"[FEE-PROCESSOR] Error processing College {college_id}: {e}", exc_info=True)
        raise self.retry(exc=e)

@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=5, 
             acks_late=True, reject_on_worker_lost=True)
def process_related_colleges_batch(self, college_ids_batch):
    """
    ACTUAL BATCH PROCESSING - consumed by college-fees-process-pull-service
    """
    batch_id = self.request.id
    processing_key = get_batch_processing_key(batch_id)
    
    try:
        logger.info(f"[FEE-PROCESSOR] Processing batch {batch_id}: {college_ids_batch}")
        
        # Check for already processed
        processed_colleges = {}
        for college_id in college_ids_batch:
            cache_key = get_college_processed_key(college_id)
            if cache.get(cache_key):
                processed_colleges[college_id] = True
                logger.info(f"[FEE-PROCESSOR] College {college_id} already processed, skipping")

        colleges_to_process = [cid for cid in college_ids_batch if cid not in processed_colleges]

        if not colleges_to_process:
            logger.info(f"[FEE-PROCESSOR] Batch {batch_id} already completed")
            return {"batch": college_ids_batch, "status": "already_completed"}

        logger.info(f"[FEE-PROCESSOR] Processing {len(colleges_to_process)} colleges in batch {batch_id}")
        cache.set(processing_key, "processing", timeout=86400)

        # Process colleges
        results = {}
        with ThreadPoolExecutor(max_workers=len(colleges_to_process)) as executor:
            futures = {
                executor.submit(process_single_related_college, cid): cid 
                for cid in colleges_to_process
            }

            for future in as_completed(futures):
                cid = futures[future]
                try:
                    results[cid] = future.result()
                    cache.set(get_college_processed_key(cid), "processed", timeout=86400)
                except Exception as e:
                    logger.error(f"[FEE-PROCESSOR] Error processing College {cid}: {e}")
                    raise self.retry(exc=e)

        cache.delete(processing_key)
        logger.info(f"[FEE-PROCESSOR] Completed batch {batch_id}")

        return {
            "service": "college-fees-process-pull-service",
            "batch": college_ids_batch, 
            "status": "success", 
            "results": results
        }

    except Exception as e:
        logger.error(f"[FEE-PROCESSOR] Batch {batch_id} failed: {e}")
        raise self.retry(exc=e)

def process_single_related_college(college_id):
    """Helper function to process a single college"""
    try:
        with transaction.atomic():
            from institutions.helpers.fee_content_helper import CollegeFees
            helper = CollegeFees(college_ids=[college_id])
            result = helper.handle(college_ids=True)
        return result
    except Exception as e:
        logger.error(f"[FEE-PROCESSOR] Error in college processing {college_id}: {e}")
        raise