import streamlit as st
import time
import PyPDF2
import json
import logging
from datetime import datetime
from io import BytesIO
from api_client import APIClient
from utils import (
    create_spending_chart,
    create_trend_chart,
    format_insight_card,
    format_action_card,
    format_chat_message,
    initialize_session_state,
    show_error_message,
    generate_spending_csv,
    format_currency,
    get_trend_indicator,
    format_percentage
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('app')

# Page config with custom theme
st.set_page_config(
    page_title="AI Credit Coach",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
initialize_session_state()

# Initialize API client (use mock=True for testing)
try:
    api_client = APIClient(mock=True)
except Exception as e:
    st.error(f"Failed to initialize API client: {str(e)}")
    st.stop()

def validate_pdf(file_bytes: bytes) -> tuple[bool, str]:
    """Validate PDF file before processing"""
    try:
        # Check if it's a valid PDF
        pdf = PyPDF2.PdfReader(BytesIO(file_bytes))
        if len(pdf.pages) == 0:
            return False, "The PDF file appears to be empty"
        if len(pdf.pages) > 12:
            return False, "PDF is too large. Please upload a single statement (max 12 pages)"
        return True, ""
    except Exception as e:
        return False, f"Invalid PDF file: {str(e)}"

def handle_file_upload(uploaded_file):
    """Process uploaded statement with enhanced error handling"""
    if uploaded_file:
        try:
            # Show processing container
            with st.container():
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                
                with col2:
                    st.markdown(
                        """
                        ### Processing Steps
                        1. ⏳ Uploading file
                        2. 🔒 Redacting sensitive data
                        3. 🤖 Analyzing content
                        4. 📊 Generating insights
                        """
                    )
            
            # Read and validate file
            file_bytes = uploaded_file.getvalue()
            is_valid, error_msg = validate_pdf(file_bytes)
            if not is_valid:
                st.error(error_msg)
                return
            
            # Upload and start analysis
            status_text.text("📤 Uploading statement...")
            progress_bar.progress(10)
            
            response = api_client.upload_statement(
                file_bytes, 
                st.session_state.user_id
            )
            
            # Store job ID
            st.session_state.job_id = response['job_id']
            progress_bar.progress(30)
            
            # Poll for completion with timeout
            start_time = time.time()
            timeout = 120  # 2 minutes timeout
            
            while True:
                status_text.text("🔍 Analyzing statement...")
                progress_bar.progress(50)
                
                status = api_client.get_analysis_status(
                    st.session_state.job_id,
                    st.session_state.user_id
                )
                
                if status['status'] == 'completed':
                    break
                    
                if time.time() - start_time > timeout:
                    raise TimeoutError("Analysis is taking longer than expected")
                    
                time.sleep(2)
            
            # Get results
            status_text.text("📊 Generating insights...")
            progress_bar.progress(80)
            
            results = api_client.get_analysis_results(
                st.session_state.job_id,
                st.session_state.user_id
            )
            
            # Add spending CSV data
            results['spending_csv'] = generate_spending_csv(
                results['spending_categories']
            )
            
            # Store results and clear chat
            st.session_state.analysis_results = results
            st.session_state.chat_history = []
            
            # Complete progress
            progress_bar.progress(100)
            status_text.empty()
            
            # Show success message with stats
            st.success(
                f"✅ Analysis complete! Found {len(results['insights'])} insights "
                f"and {len(results['actions'])} recommended actions."
            )
            
        except TimeoutError as e:
            show_error_message(
                "Analysis is taking longer than expected. Please try again or "
                "contact support if the issue persists.",
                level="error"
            )
            st.session_state.job_id = None
            
        except Exception as e:
            show_error_message(str(e), level="error")
            st.session_state.job_id = None

def main():
    st.title("💳 AI Credit Coach")
    
    # Sidebar for settings and filters
    with st.sidebar:
        st.header("Settings & Filters")
        
        # Category filter
        categories = list(st.session_state.analysis_results.get('spending_categories', {}).keys()) if st.session_state.analysis_results else []
        selected_categories = st.multiselect(
            "Filter Categories",
            categories,
            default=categories
        )
        
        # Impact threshold for insights
        min_impact = st.slider(
            "Minimum Impact Score",
            0, 10, 0,
            help="Filter insights by minimum impact score"
        )
        
        # Export options
        st.subheader("Export Options")
        if st.button("Export Analysis Report"):
            report_data = {
                'timestamp': datetime.now().isoformat(),
                'analysis': st.session_state.analysis_results,
                'chat_history': st.session_state.chat_history
            }
            st.download_button(
                "Download Report (JSON)",
                data=json.dumps(report_data, indent=2),
                file_name="credit-analysis-report.json",
                mime="application/json"
            )
    
    # File upload section
    st.subheader("Upload Your Statement")
    
    # Add help text
    st.markdown(
        """
        📋 **Instructions:**
        1. Upload your credit card statement in PDF format
        2. Wait for the AI to analyze it (typically 30-60 seconds)
        3. Explore insights and chat with the AI about your statement
        
        _All sensitive information is automatically redacted for your security._
        """
    )
    
    uploaded_file = st.file_uploader(
        "Upload your credit card statement (PDF)",
        type=['pdf'],
        help="Maximum 12 pages, single statement only"
    )
    
    if uploaded_file:
        handle_file_upload(uploaded_file)
    
    # Display results if available
    if st.session_state.analysis_results:
        results = st.session_state.analysis_results
        
        # Add tabs for better organization
        tab1, tab2, tab3, tab4 = st.tabs([
            "📊 Analysis & Insights",
            "💰 Spending Breakdown",
            "📈 Trends & Metrics",
            "💬 Q&A Assistant"
        ])
        
        with tab1:
            # Narrative summary in a nice box
            st.markdown(
                f"""
                <div style='padding: 1rem; border-radius: 0.5rem; border: 1px solid #ddd; background-color: #f8f9fa; margin-bottom: 1rem;'>
                    <h3>Statement Summary</h3>
                    <p>{results['narrative']}</p>
                </div>
                """,
                unsafe_allow_html=True
            )
            
            # Two-column layout for insights and actions
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("📊 Key Insights")
                # Filter insights by impact score
                filtered_insights = [
                    insight for insight in results['insights']
                    if insight.get('impact', 0) >= min_impact
                ]
                for insight in filtered_insights:
                    format_insight_card(insight)
            
            with col2:
                st.subheader("💡 Recommended Actions")
                total_savings = sum(
                    action.get('savings', 0) 
                    for action in results['actions']
                )
                if total_savings > 0:
                    st.info(
                        f"Total potential savings: {format_currency(total_savings)}"
                    )
                for action in results['actions']:
                    format_action_card(action)
        
        with tab2:
            # Spending breakdown chart
            st.subheader("Spending Breakdown")
            if 'spending_categories' in results:
                # Filter categories based on selection
                filtered_categories = {
                    k: v for k, v in results['spending_categories'].items()
                    if k in selected_categories
                }
                
                fig = create_spending_chart(filtered_categories)
                st.plotly_chart(fig, use_container_width=True)
                
                # Add detailed breakdown table
                st.subheader("Detailed Breakdown")
                total_spend = sum(filtered_categories.values())
                
                # Create two columns for the table
                col1, col2 = st.columns(2)
                
                for i, (category, amount) in enumerate(
                    sorted(
                        filtered_categories.items(),
                        key=lambda x: x[1],
                        reverse=True
                    )
                ):
                    # Alternate between columns
                    with col1 if i % 2 == 0 else col2:
                        percentage = (amount / total_spend * 100)
                        st.markdown(
                            f"""
                            <div style='padding: 0.5rem; border-radius: 0.3rem; background-color: #f8f9fa; margin-bottom: 0.5rem;'>
                                <strong>{category}</strong><br/>
                                {format_currency(amount)} ({percentage:.1f}%)
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                
                # Add download button for data
                st.download_button(
                    "Download Spending Data (CSV)",
                    data=results.get('spending_csv', ''),
                    file_name="spending_breakdown.csv",
                    mime="text/csv",
                )
        
        with tab3:
            # Trends and metrics tab
            st.subheader("Key Metrics")
            
            # Create metric cards in a grid
            m1, m2, m3 = st.columns(3)
            
            with m1:
                st.metric(
                    "Total Potential Savings",
                    format_currency(total_savings),
                    get_trend_indicator(total_savings)
                )
            
            with m2:
                avg_impact = sum(
                    insight.get('impact', 0) 
                    for insight in results['insights']
                ) / len(results['insights'])
                st.metric(
                    "Average Impact Score",
                    f"{avg_impact:.1f}/10",
                    None
                )
            
            with m3:
                st.metric(
                    "Actions Identified",
                    len(results['actions']),
                    None
                )
            
            # Add trend visualization if available
            if 'trends' in results:
                st.subheader("Spending Trends")
                trend_fig = create_trend_chart(results['trends'])
                st.plotly_chart(trend_fig, use_container_width=True)
        
        with tab4:
            # Q&A Section with enhanced UI
            st.subheader("💬 Ask Me Anything")
            
            # Add suggested questions
            if not st.session_state.chat_history:
                st.info(
                    "Try asking questions like:\n"
                    "- What fees did I pay this month?\n"
                    "- How can I reduce my interest charges?\n"
                    "- What's my largest expense category?\n"
                    "- Compare my spending to last month\n"
                    "- Explain my rewards earnings"
                )
            
            # Create a container for chat history
            chat_container = st.container()
            
            # Display chat history
            with chat_container:
                for message in st.session_state.chat_history:
                    format_chat_message(
                        message,
                        is_user=message.get('is_user', False)
                    )
            
            # Chat input at the bottom
            st.markdown("<br/>" * 2, unsafe_allow_html=True)
            if question := st.chat_input(
                "Ask a question about your statement...",
                key="chat_input"
            ):
                # Add user message to history
                user_message = {'question': question, 'is_user': True}
                st.session_state.chat_history.append(user_message)
                
                # Show thinking animation
                with st.spinner("🤔 Thinking..."):
                    try:
                        response = api_client.ask_question(
                            st.session_state.job_id,
                            st.session_state.user_id,
                            question
                        )
                        
                        # Add AI response to history
                        st.session_state.chat_history.append(response)
                        
                        # Rerun to update chat display
                        st.rerun()
                        
                    except Exception as e:
                        show_error_message(
                            "Sorry, I couldn't process your question. "
                            "Please try again.",
                            level="error"
                        )
    
    else:
        # Show welcome message when no statement is uploaded
        st.info(
            "👋 Welcome to AI Credit Coach! Upload your credit card statement "
            "to get personalized insights and recommendations. Don't worry - "
            "all sensitive information is automatically redacted."
        )

if __name__ == "__main__":
    main()