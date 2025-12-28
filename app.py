import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# --- Page Configuration ---
st.set_page_config(
    page_title="Childcare Management Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🧸 Childcare Management Dashboard")

# --- Data Loading Functions ---

@st.cache_data
def load_responses(file_path):
    """Loads and cleans the Waitlist Responses CSV."""
    try:
        df = pd.read_csv(file_path)
        # Standardize column names for easier access
        df.columns = [c.strip() for c in df.columns]
        return df
    except FileNotFoundError:
        return None

@st.cache_data
def load_time_series(file_path, value_name="Value"):
    """
    Loads CSVs where the first column is the category and subsequent columns are dates.
    Transposes them into a tidy format for plotting.
    """
    try:
        # specific handling for the structure where headers are dates
        df = pd.read_csv(file_path)

        # Rename the first unnamed column to 'Category'
        df.rename(columns={df.columns[0]: 'Category'}, inplace=True)

        # Filter out empty rows or rows that are just totals if needed
        df = df.dropna(subset=['Category'])

        # Melt the dataframe: Unpivot date columns to rows
        # We assume columns 1 onwards are dates
        date_cols = df.columns[1:]
        df_melted = df.melt(id_vars=['Category'], value_vars=date_cols, var_name='Date', value_name=value_name)

        # Convert Date to datetime objects
        df_melted['Date'] = pd.to_datetime(df_melted['Date'], errors='coerce')

        # Clean currency or string formatting if present
        if df_melted[value_name].dtype == object:
            df_melted[value_name] = df_melted[value_name].astype(str).str.replace('$', '').str.replace(',', '')
            df_melted[value_name] = pd.to_numeric(df_melted[value_name], errors='coerce')

        return df_melted
    except Exception as e:
        st.error(f"Error loading {file_path}: {e}")
        return pd.DataFrame()

# --- Load Data ---
# Map filenames to variables
FILE_RESPONSES = "Waitlist Only - Responses.csv"
FILE_ROOM_CALCS = "Waitlist Only - RoomTotalCalcs.csv"
FILE_PROFIT = "Waitlist Only - ProfitProjection.csv"
FILE_INCOME = "Waitlist Only - IncomeProjection.csv"

# Load datasets
df_responses = load_responses(FILE_RESPONSES)
df_occupancy = load_time_series(FILE_ROOM_CALCS, value_name="Count")
df_profit = load_time_series(FILE_PROFIT, value_name="Amount")

# --- Sidebar Navigation ---
st.sidebar.header("Navigation")
page = st.sidebar.radio("Go to", ["Waitlist Overview", "Capacity Planning", "Financial Projections"])

# --- Tab 1: Waitlist Overview ---
if page == "Waitlist Overview":
    st.header("📋 Waitlist & Applicant Overview")

    if df_responses is not None:
        # Top level metrics
        col1, col2 = st.columns(2)
        col1.metric("Total Waitlist Entries", len(df_responses))

        # Filters
        st.subheader("Filter Data")
        if 'What type of childcare are you interested in?' in df_responses.columns:
            care_type_filter = st.multiselect(
                "Filter by Care Type",
                options=df_responses['What type of childcare are you interested in?'].unique(),
                default=df_responses['What type of childcare are you interested in?'].unique()
            )
            df_filtered = df_responses[df_responses['What type of childcare are you interested in?'].isin(care_type_filter)]
        else:
            df_filtered = df_responses

        # Data Table
        st.dataframe(df_filtered, use_container_width=True)

        # Charts
        c1, c2 = st.columns(2)
        with c1:
            if 'Child\'s Date of Birth or Due Date' in df_filtered.columns:
                st.caption("Child Age Distribution (Approximated by Birth Year)")
                df_filtered['Birth Year'] = pd.to_datetime(df_filtered['Child\'s Date of Birth or Due Date'], errors='coerce').dt.year
                birth_counts = df_filtered['Birth Year'].value_counts().reset_index()
                birth_counts.columns = ['Year', 'Count']
                fig_bar = px.bar(birth_counts, x='Year', y='Count', title="Applicants by Birth Year")
                st.plotly_chart(fig_bar, use_container_width=True)

        with c2:
            if 'How did you hear about our childcare services?' in df_filtered.columns:
                source_counts = df_filtered['How did you hear about our childcare services?'].value_counts().reset_index()
                source_counts.columns = ['Source', 'Count']
                fig_pie = px.pie(source_counts, names='Source', values='Count', title="Marketing Source")
                st.plotly_chart(fig_pie, use_container_width=True)

    else:
        st.warning(f"Could not find '{FILE_RESPONSES}'. Please ensure the file is in the directory.")

# --- Tab 2: Capacity Planning ---
elif page == "Capacity Planning":
    st.header("🏫 Capacity & Occupancy Projections")

    if not df_occupancy.empty:
        # Filter out rows that might be totals or calculations if simpler view is needed
        # Assuming 'Total' or 'Actual Teaching Staff Count' might be in the Category column

        # Main Line Chart
        st.subheader("Projected Enrollment by Room")

        # Allow user to select which lines to view
        categories = df_occupancy['Category'].unique()
        selected_cats = st.multiselect("Select Rooms/Metrics", categories, default=[c for c in categories if "Total" not in c])

        df_chart = df_occupancy[df_occupancy['Category'].isin(selected_cats)]

        fig = px.line(
            df_chart,
            x='Date',
            y='Count',
            color='Category',
            markers=True,
            title="Projected Counts Over Time"
        )
        st.plotly_chart(fig, use_container_width=True)

        # Raw Data Expander
        with st.expander("View Raw Capacity Data"):
            st.dataframe(df_occupancy.pivot(index='Category', columns='Date', values='Count'))

    else:
        st.warning(f"Could not process '{FILE_ROOM_CALCS}'.")

# --- Tab 3: Financial Projections ---
elif page == "Financial Projections":
    st.header("💰 Financial Health")

    if not df_profit.empty:
        # Separate Profit from Costs for better visualization if possible
        # We look for keywords like "Profit", "Cost", "Income"

        st.subheader("Profit vs. Costs Over Time")

        # Specific selection for the main financial graph
        cats = df_profit['Category'].unique()
        selected_fin = st.multiselect("Select Metrics to Plot", cats, default=cats[:3])

        df_fin_chart = df_profit[df_profit['Category'].isin(selected_fin)]

        fig_fin = px.line(
            df_fin_chart,
            x='Date',
            y='Amount',
            color='Category',
            markers=True,
            title="Monthly Financial Projections"
        )
        # Format y-axis as currency
        fig_fin.update_layout(yaxis_tickprefix="$")

        st.plotly_chart(fig_fin, use_container_width=True)

        # Highlight Cumulative Profit if available
        # Simple calculation example (summing visible data)
        st.metric("Total Projected Value (Sum of selected)", f"${df_fin_chart['Amount'].sum():,.2f}")

    else:
        st.warning(f"Could not process '{FILE_PROFIT}'.")

# --- Footer ---
st.markdown("---")
st.caption("Dashboard generated using Streamlit based on uploaded CSV data.")
