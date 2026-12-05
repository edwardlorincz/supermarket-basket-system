"""Starts the Supermarket Basket Data Management and AI-Ready Analytics
System.

Run from the Project folder with:  streamlit run main.py

This file creates the objects the system is made of, hands them to the
user interface and starts it. It holds no other logic.
"""

from basket_system.activity_logger import ActivityLogger
from basket_system.algorithm_service import AlgorithmService
from basket_system.basket_analytics import BasketAnalytics
from basket_system.basket_repository import BasketRepository
from basket_system.data_cleaner import DataCleaner
from basket_system.data_loader import DataLoader
from basket_system.database_manager import (
    DatabaseManager,
    DatabaseManagerError,
)
from basket_system.input_validator import InputValidator
from basket_system.report_exporter import ReportExporter
from basket_system.settings import Settings, SettingsError
from basket_system.statistics_queries import StatisticsQueries
from basket_system.user_interface import UserInterface
from basket_system.visualisation_service import VisualisationService


def main():
    """Create the system's objects and start the user interface."""
    try:
        settings = Settings("settings.ini")
        database_manager = DatabaseManager.get_instance(
            settings.database_path
        )
    except (SettingsError, DatabaseManagerError) as error:
        UserInterface.show_start_up_error(str(error))
        return

    data_loader = DataLoader(settings.dataset_path)
    input_validator = InputValidator()
    data_cleaner = DataCleaner(input_validator, settings.date_format)
    basket_repository = BasketRepository(database_manager)
    activity_logger = ActivityLogger(settings.log_path)
    # The logger hears about every basket added, updated or deleted.
    basket_repository.subscribe(activity_logger)

    statistics_queries = StatisticsQueries(database_manager)
    basket_analytics = BasketAnalytics(statistics_queries, input_validator)
    algorithm_service = AlgorithmService(
        basket_repository, statistics_queries, input_validator, settings
    )
    visualisation_service = VisualisationService()
    report_exporter = ReportExporter(
        basket_analytics, algorithm_service, basket_repository
    )

    user_interface = UserInterface(
        settings, data_loader, input_validator, data_cleaner,
        basket_repository, activity_logger, basket_analytics,
        algorithm_service, visualisation_service, report_exporter,
    )
    user_interface.run()


if __name__ == "__main__":
    main()
