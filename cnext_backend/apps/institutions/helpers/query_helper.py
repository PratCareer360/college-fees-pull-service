class QueryForCollegeGraphData:
    def __init__(self, college_id, stream_id, max_year) -> None:
        self.college_id = college_id
        self.stream_id = stream_id
        self.max_year = max_year
    
    def get_query(self):
        # SQL query for calculating sum of no_placed, graduating_students, male_students, female_students, total_students, economical_backward, socially_challenged
        # And AVG of median_salary on the basis of college id, stream, max_year
        my_query = f"""SELECT
                        1 as id ,
                        `college_placements`.`college_id`,
                        `colleges`.`name`,
                        `college_placements`.`student_count_hs`,
                        SUM(`college_placements`.`no_placed`) AS `no_placed`,
                        AVG(`college_placements`.`median_salary`) AS `median_salary`,
                        SUM(`college_placements`.`graduating_students`) AS `graduating_students`,
                        SUM(`college_placements`.`male_students`) AS `male_students`,
                        SUM(`college_placements`.`female_students`) AS `female_students`,
                        SUM(`college_placements`.`total_students`) AS `total_students`,
                        SUM(`college_placements`.`economical_backward`) AS `economical_backward`,
                        SUM(`college_placements`.`socially_challenged`) AS `socially_challenged`,
                        SUM(`college_placements`.`admitted_students`) AS `admitted_students`
                    FROM
                        `college_placements`
                    INNER JOIN `colleges` ON
                        (`college_placements`.`college_id` = `colleges`.`id`)
                    WHERE
                        (`college_placements`.`college_id` = {self.college_id}
                            AND `college_placements`.`published` = 'published'
                            AND `college_placements`.`stream_id` = {self.stream_id}
                            AND `college_placements`.`year` = {self.max_year});"""
        return my_query
    


class QueryForCollegeGraphDatav1:
    def __init__(self, college_ids, stream_id, max_year):
        self.college_ids = college_ids  # Expecting a list of college IDs
        self.stream_id = stream_id
        self.max_year = max_year

    def get_query(self):
        if not self.college_ids:  # Handle empty list case
            return None

        college_ids_str = ', '.join(map(str, self.college_ids))  # Convert list to SQL-safe string

        my_query = f"""
        SELECT
            `college_placements`.`id` AS `id`,
            `college_placements`.`college_id`,
            `colleges`.`name`,
            `college_placements`.`student_count_hs`,
            SUM(`college_placements`.`no_placed`) AS `no_placed`,
            AVG(`college_placements`.`median_salary`) AS `median_salary`,
            SUM(`college_placements`.`graduating_students`) AS `graduating_students`,
            SUM(`college_placements`.`male_students`) AS `male_students`,
            SUM(`college_placements`.`female_students`) AS `female_students`,
            SUM(`college_placements`.`total_students`) AS `total_students`,
            SUM(`college_placements`.`economical_backward`) AS `economical_backward`,
            SUM(`college_placements`.`socially_challenged`) AS `socially_challenged`,
            SUM(`college_placements`.`admitted_students`) AS `admitted_students`
        FROM
            `college_placements`
        INNER JOIN `colleges` ON
            (`college_placements`.`college_id` = `colleges`.`id`)
        WHERE
            `college_placements`.`college_id` IN ({college_ids_str})
            AND `college_placements`.`published` = 'published'
            AND `college_placements`.`stream_id` = {self.stream_id}
            AND `college_placements`.`year` = {self.max_year}
        GROUP BY `college_placements`.`id`, `college_placements`.`college_id`;
        """  
        
        return my_query
