"""
HR Analytics Tool Functions
Provides analytics capabilities for employee performance, retention, and operational metrics.
These functions replace Unity Catalog UDFs and work directly with CSV data files.
"""

import pandas as pd
import os
from typing import Dict, Any
from datetime import datetime


class HRAnalytics:
    """HR Analytics engine for workforce insights"""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = data_dir
        self._load_data()
    
    def _load_data(self):
        """Load all CSV files into pandas DataFrames"""
        try:
            self.employees = pd.read_csv(os.path.join(self.data_dir, "employee_records.csv"))
            self.compensation = pd.read_csv(os.path.join(self.data_dir, "compensation_data.csv"))
            self.performance = pd.read_csv(os.path.join(self.data_dir, "performance_reviews.csv"))
            self.hr_cases = pd.read_csv(os.path.join(self.data_dir, "hr_cases.csv"))
            self.procedures = pd.read_csv(os.path.join(self.data_dir, "internal_procedures.csv"))
            self.policies = pd.read_csv(os.path.join(self.data_dir, "public_policies.csv"))
            
            # Convert date columns
            self.employees['hire_date'] = pd.to_datetime(self.employees['hire_date'])
            self.performance['review_date'] = pd.to_datetime(self.performance['review_date'])
            
        except Exception as e:
            print(f"Error loading data: {e}")
            raise
    
    def analyze_performance(self, department: str = None, min_rating: float = None) -> Dict[str, Any]:
        """
        Analyze employee performance, tenure, retention, and compensation.
        
        Args:
            department: Filter by department (optional)
            min_rating: Filter by minimum performance rating (optional)
            
        Returns:
            Dictionary with performance analytics and insights
        """
        # Merge datasets
        df = self.employees.merge(self.performance, on='employee_id', how='left')
        df = df.merge(self.compensation, on='employee_id', how='left')
        
        # Apply filters
        if department:
            df = df[df['department'].str.lower() == department.lower()]
        
        if min_rating:
            df = df[df['rating'] >= min_rating]
        
        # Calculate tenure in years
        current_date = datetime.now()
        df['tenure_years'] = (current_date - df['hire_date']).dt.days / 365.25
        
        # Performance metrics
        avg_rating = df['rating'].mean()
        rating_by_dept = df.groupby('department')['rating'].mean().to_dict()
        
        # Compensation analysis
        avg_salary = df['base_salary'].mean()
        salary_by_dept = df.groupby('department')['base_salary'].mean().to_dict()
        
        # Tenure analysis
        avg_tenure = df['tenure_years'].mean()
        tenure_by_dept = df.groupby('department')['tenure_years'].mean().to_dict()
        
        # Top performers
        top_performers = df.nlargest(5, 'rating')[['employee_id', 'first_name', 'last_name', 
                                                     'department', 'rating', 'base_salary']].to_dict('records')
        
        # Compensation vs Performance correlation
        high_performers = df[df['rating'] >= 4.5]
        low_performers = df[df['rating'] < 3.5]
        
        # Helper function to convert to JSON-safe types
        def safe_float(val):
            if pd.isna(val) or val is None:
                return 0.0
            return float(round(val, 2))
        
        def safe_int(val):
            if pd.isna(val) or val is None:
                return 0
            return int(val)
        
        result = {
            "summary": {
                "total_employees_analyzed": safe_int(len(df)),
                "average_performance_rating": safe_float(avg_rating),
                "average_salary": safe_float(avg_salary),
                "average_tenure_years": safe_float(avg_tenure)
            },
            "performance_by_department": {str(k): safe_float(v) for k, v in rating_by_dept.items()},
            "salary_by_department": {str(k): safe_float(v) for k, v in salary_by_dept.items()},
            "tenure_by_department": {str(k): safe_float(v) for k, v in tenure_by_dept.items()},
            "top_performers": [{str(k): (safe_float(v) if isinstance(v, (int, float)) else str(v)) for k, v in emp.items()} for emp in top_performers],
            "insights": {
                "high_performer_avg_salary": safe_float(high_performers['base_salary'].mean()) if len(high_performers) > 0 else 0.0,
                "low_performer_avg_salary": safe_float(low_performers['base_salary'].mean()) if len(low_performers) > 0 else 0.0,
                "retention_risk": safe_int(len(df[df['tenure_years'] < 1])),
                "high_tenure_employees": safe_int(len(df[df['tenure_years'] > 3]))
            }
        }
        
        return result
    
    def analyze_operations(self, department: str = None, case_status: str = None) -> Dict[str, Any]:
        """
        Analyze HR operations including cases, department comparisons, and operational risks.
        
        Args:
            department: Filter by department (optional)
            case_status: Filter by case status (optional)
            
        Returns:
            Dictionary with operational analytics and insights
        """
        # Load and prepare data
        cases_df = self.hr_cases.copy()
        emp_df = self.employees.copy()
        
        # Merge to get department info
        cases_with_dept = cases_df.merge(emp_df[['employee_id', 'department']], 
                                          on='employee_id', how='left')
        
        # Apply filters
        if department:
            cases_with_dept = cases_with_dept[cases_with_dept['department'].str.lower() == department.lower()]
        
        if case_status:
            cases_with_dept = cases_with_dept[cases_with_dept['status'].str.lower() == case_status.lower()]
        
        # Case analysis
        total_cases = len(cases_with_dept)
        cases_by_dept = cases_with_dept.groupby('department').size().to_dict()
        cases_by_type = cases_with_dept.groupby('case_type').size().to_dict()
        cases_by_status = cases_with_dept.groupby('status').size().to_dict()
        
        # Priority analysis
        high_priority_cases = len(cases_with_dept[cases_with_dept['priority'] == 'High'])
        
        # Recent cases (assuming case_id or date pattern)
        recent_cases = cases_with_dept.head(10)[['case_id', 'employee_id', 'case_type', 
                                                   'priority', 'status', 'department']].to_dict('records')
        
        # Employee headcount by department
        dept_headcount = emp_df.groupby('department').size().to_dict()
        
        # Case rate per department (cases per 10 employees)
        case_rate = {}
        for dept in cases_by_dept:
            if dept in dept_headcount:
                case_rate[dept] = round((cases_by_dept[dept] / dept_headcount[dept]) * 10, 2)
        
        # Helper function to convert to JSON-safe types
        def safe_int(val):
            if pd.isna(val) or val is None:
                return 0
            return int(val)
        
        def safe_float(val):
            if pd.isna(val) or val is None:
                return 0.0
            return float(round(val, 2))
        
        result = {
            "summary": {
                "total_cases": safe_int(total_cases),
                "high_priority_cases": safe_int(high_priority_cases),
                "open_cases": safe_int(cases_by_status.get('Open', 0)),
                "departments_analyzed": safe_int(len(cases_by_dept))
            },
            "cases_by_department": {str(k): safe_int(v) for k, v in cases_by_dept.items()},
            "cases_by_type": {str(k): safe_int(v) for k, v in cases_by_type.items()},
            "cases_by_status": {str(k): safe_int(v) for k, v in cases_by_status.items()},
            "case_rate_per_10_employees": {str(k): safe_float(v) for k, v in case_rate.items()},
            "department_headcount": {str(k): safe_int(v) for k, v in dept_headcount.items()},
            "recent_cases": [{str(k): str(v) for k, v in case.items()} for case in recent_cases],
            "risk_indicators": {
                "departments_with_high_case_volume": [str(dept) for dept, count in cases_by_dept.items() if count > 3],
                "critical_issues": safe_int(high_priority_cases),
                "operational_risk_score": safe_float(high_priority_cases / total_cases * 100) if total_cases > 0 else 0.0
            }
        }
        
        return result
    
    def get_employee_details(self, employee_id: str = None) -> Dict[str, Any]:
        """
        Get detailed information about an employee or all employees.
        
        Args:
            employee_id: Specific employee ID (optional)
            
        Returns:
            Employee details including performance and compensation
        """
        df = self.employees.merge(self.performance, on='employee_id', how='left')
        df = df.merge(self.compensation, on='employee_id', how='left')
        
        if employee_id:
            df = df[df['employee_id'] == employee_id]
        
        # Anonymize sensitive data
        df['ssn'] = df['ssn'].apply(lambda x: 'XXX-XX-' + str(x).split('-')[-1] if pd.notna(x) else 'N/A')
        df['phone'] = '***-****'
        
        # Convert to JSON-safe types
        records = []
        for record in df.to_dict('records'):
            safe_record = {}
            for k, v in record.items():
                if pd.isna(v):
                    safe_record[str(k)] = None
                elif isinstance(v, (pd.Timestamp,)):
                    safe_record[str(k)] = str(v)
                elif isinstance(v, (int, float)):
                    safe_record[str(k)] = float(v) if isinstance(v, float) else int(v)
                else:
                    safe_record[str(k)] = str(v)
            records.append(safe_record)
        
        return {"employees": records, "count": int(len(records))}
    
    def get_compensation_trends(self) -> Dict[str, Any]:
        """
        Analyze compensation trends across the organization.
        
        Returns:
            Compensation statistics and trends
        """
        df = self.employees.merge(self.compensation, on='employee_id', how='left')
        
        # Calculate total compensation
        df['total_compensation'] = df['base_salary'] + df['bonus'] + df['stock_options']
        
        # Statistics by department
        dept_stats_raw = df.groupby('department').agg({
            'base_salary': ['mean', 'min', 'max'],
            'bonus': 'mean',
            'total_compensation': 'mean'
        }).round(2)
        
        # Convert to JSON-safe nested dict
        dept_stats = {}
        for dept in dept_stats_raw.index:
            dept_stats[str(dept)] = {
                "base_salary_mean": float(dept_stats_raw.loc[dept, ('base_salary', 'mean')]),
                "base_salary_min": float(dept_stats_raw.loc[dept, ('base_salary', 'min')]),
                "base_salary_max": float(dept_stats_raw.loc[dept, ('base_salary', 'max')]),
                "bonus_mean": float(dept_stats_raw.loc[dept, ('bonus', 'mean')]),
                "total_compensation_mean": float(dept_stats_raw.loc[dept, ('total_compensation', 'mean')])
            }
        
        # Overall statistics
        overall_stats = {
            "avg_base_salary": float(round(df['base_salary'].mean(), 2)),
            "median_base_salary": float(round(df['base_salary'].median(), 2)),
            "avg_bonus": float(round(df['bonus'].mean(), 2)),
            "avg_total_compensation": float(round(df['total_compensation'].mean(), 2)),
            "salary_range": {
                "min": float(round(df['base_salary'].min(), 2)),
                "max": float(round(df['base_salary'].max(), 2))
            }
        }
        
        return {
            "overall_statistics": overall_stats,
            "department_statistics": dept_stats,
            "total_payroll": float(round(df['total_compensation'].sum(), 2))
        }


# Global instance for easy access
_analytics_instance = None

def get_analytics_instance():
    """Get or create the global HR Analytics instance"""
    global _analytics_instance
    if _analytics_instance is None:
        _analytics_instance = HRAnalytics()
    return _analytics_instance


# Tool functions for agent
def analyze_performance(department: str = None, min_rating: float = None) -> str:
    """
    Analyze employee performance, tenure, retention, and compensation.
    Use this tool to get insights about workforce performance metrics.
    """
    analytics = get_analytics_instance()
    result = analytics.analyze_performance(department, min_rating)
    return str(result)


def analyze_operations(department: str = None, case_status: str = None) -> str:
    """
    Analyze HR operations including cases, department comparisons, and operational risks.
    Use this tool to understand HR case trends and operational challenges.
    """
    analytics = get_analytics_instance()
    result = analytics.analyze_operations(department, case_status)
    return str(result)
