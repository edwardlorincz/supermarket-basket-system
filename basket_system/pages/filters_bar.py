"""The Filters bar, used by the Records and Statistics pages.

FiltersBar draws the filter fields, checks them with InputValidator and
keeps the chosen Filter in the session, so both pages follow it.
"""

from datetime import datetime

import streamlit as st

from basket_system.filter import Filter
from basket_system.pages.screen_part import ScreenPart


class FiltersBar(ScreenPart):
    """Draws the filters and keeps the chosen Filter."""

    def __init__(self, activity_logger, report_exporter, input_validator,
                 basket_repository):
        """Remember the validator and the repository the filters ask."""
        super().__init__(activity_logger, report_exporter)
        self._input_validator = input_validator
        self._basket_repository = basket_repository

    def draw(self):
        """Show the Filters bar, and apply the choices when asked."""
        current = st.session_state["filter"]
        key = "filters_" + str(st.session_state["filters_version"]) + "_"
        any_choice = "Any"

        label = "Filters"
        if not current.is_empty():
            label = "Filters · " + current.describe()

        item_choices = [any_choice] + self._basket_repository.item_names()
        year_choices = [any_choice]
        for year in self._basket_repository.years():
            year_choices.append(str(year))
        month_choices = [any_choice] + Filter.MONTHS

        # Each field starts at what is applied now. Records and
        # Statistics share the filters, and a page's fields start afresh
        # when the user comes to it, so without this a field could look
        # empty while its filter is still applied.
        member_start = ""
        if current.member_number is not None:
            member_start = str(current.member_number)
        item_start = 0
        if current.item in item_choices:
            item_start = item_choices.index(current.item)
        month_start = 0
        if current.month is not None:
            month_start = current.month
        year_start = 0
        if str(current.year) in year_choices:
            year_start = year_choices.index(str(current.year))

        # A form, so the choices are sent together when a button is
        # pressed and not one at a time as they are typed.
        with st.expander(label), st.form(key + "form", border=False):
            first_row = st.columns(4)
            member_text = first_row[0].text_input(
                "Member number", value=member_start, placeholder=any_choice,
                key=key + "member",
            )
            item_choice = first_row[1].selectbox(
                "Item", item_choices, index=item_start, key=key + "item"
            )
            month_choice = first_row[2].selectbox(
                "Month", month_choices, index=month_start, key=key + "month"
            )
            year_choice = first_row[3].selectbox(
                "Year", year_choices, index=year_start, key=key + "year"
            )

            second_row = st.columns(4)
            date_from = second_row[0].date_input(
                "Date from", value=self._picker_date(current.date_from),
                format="YYYY-MM-DD",
                min_value="2000-01-01", max_value="today", key=key + "from",
            )
            date_to = second_row[1].date_input(
                "Date to", value=self._picker_date(current.date_to),
                format="YYYY-MM-DD",
                min_value="2000-01-01", max_value="today", key=key + "to",
            )
            smallest = second_row[2].number_input(
                "Smallest basket", value=current.smallest_basket,
                min_value=1, step=1,
                placeholder=any_choice, key=key + "smallest",
            )
            largest = second_row[3].number_input(
                "Largest basket", value=current.largest_basket,
                min_value=1, step=1,
                placeholder=any_choice, key=key + "largest",
            )

            with st.container(horizontal=True, horizontal_alignment="right"):
                clear = st.form_submit_button(
                    "Clear filters", width="content"
                )
                apply = st.form_submit_button(
                    "Apply", type="primary", width="content"
                )

            if clear:
                st.session_state["filter"] = Filter()
                # New keys give every field back its empty starting value.
                st.session_state["filters_version"] += 1
                st.session_state["table_version"] += 1
                st.rerun()

            if apply:
                problems = []

                member_number = None
                if member_text.strip() != "":
                    reason = self._input_validator.check_member_number(
                        member_text
                    )
                    if reason is None:
                        member_number = int(member_text.strip())
                    else:
                        problems.append(reason)

                from_text = self._stored_date(date_from)
                to_text = self._stored_date(date_to)
                reason = self._input_validator.check_date_order(
                    from_text, to_text
                )
                if reason is not None:
                    problems.append(reason)
                reason = self._input_validator.check_basket_sizes(
                    smallest, largest
                )
                if reason is not None:
                    problems.append(reason)

                if len(problems) > 0:
                    for problem in problems:
                        st.error(problem)
                    return

                item = None
                if item_choice != any_choice:
                    item = item_choice
                month = None
                if month_choice != any_choice:
                    month = Filter.MONTHS.index(month_choice) + 1
                year = None
                if year_choice != any_choice:
                    year = int(year_choice)

                st.session_state["filter"] = Filter(
                    member_number=member_number, item=item,
                    date_from=from_text, date_to=to_text, month=month,
                    year=year, smallest_basket=smallest,
                    largest_basket=largest,
                )
                st.session_state["table_version"] += 1
                st.rerun()

    def _picker_date(self, text):
        """Return YYYY-MM-DD text as a date for a date picker, or None."""
        if text is None:
            return None
        return datetime.strptime(text, self.STORED_DATE).date()
