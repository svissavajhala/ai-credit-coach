import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from typing import Dict, Any, List
import streamlit as st
import io

def create_spending_chart(categories: Dict[str, float]) -> go.Figure:
    """Create a spending breakdown chart"""
    df = pd.DataFrame(list(categories.items()), columns=['Category', 'Amount'])
    
    fig = go.Figure(data=[
        go.Bar(
            x=df['Category'],
            y=df['Amount'],
            text=df['Amount'].apply(lambda x: f'${x:,.0f}'),
            textposition='auto',
            marker_color='rgb(26, 118, 255)',
            hovertemplate='%{x}<br>$%{y:,.2f}<extra></extra>'
        )
    ])
    
    fig.update_layout(
        title={
            'text': 'Spending by Category',
            'y': 0.95,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top'
        },
        xaxis_title='Category',
        yaxis_title='Amount ($)',
        template='plotly_white',
        height=400,
        showlegend=False,
        margin=dict(t=30, b=0, l=0, r=0)
    )
    
    return fig

def create_trend_chart(trends: List[Dict[str, Any]]) -> go.Figure:
    """Create a line chart showing spending trends over time"""
    df = pd.DataFrame(trends)
    
    fig = px.line(
        df,
        x='date',
        y='amount',
        color='category',
        line_shape='spline',
        title='Monthly Spending Trends'
    )
    
    fig.update_layout(
        xaxis_title='Date',
        yaxis_title='Amount ($)',
        hovermode='x unified',
        template='plotly_white',
        height=400,
        margin=dict(t=30, b=0, l=0, r=0)
    )
    
    # Add hover template
    fig.update_traces(
        hovertemplate='%{y:$,.2f}'
    )
    
    return fig

def format_insight_card(insight: Dict[str, Any]) -> None:
    """Format and display an insight card"""
    impact = insight.get('impact', 0)
    color = get_impact_color(impact)
    
    st.markdown(
        f"""
        <div style='padding: 1rem; border-radius: 0.5rem; background-color: {color}; margin-bottom: 1rem;'>
            <h4>{insight['category']}</h4>
            <p>{insight['description']}</p>
            {f"<p><strong>Impact Score:</strong> {impact}/10</p>" if impact else ""}
        </div>
        """,
        unsafe_allow_html=True
    )

def format_action_card(action: Dict[str, Any]) -> None:
    """Format and display an action card"""
    st.markdown(
        f"""
        <div style='padding: 1rem; border-radius: 0.5rem; border: 1px solid #ddd; margin-bottom: 1rem;'>
            <h4>💡 Recommended Action</h4>
            <p><strong>{action['action']}</strong></p>
            <p>{action['benefit']}</p>
            {f"<p><strong>Potential Savings:</strong> {format_currency(action.get('savings', 0))}</p>" if 'savings' in action else ""}
        </div>
        """,
        unsafe_allow_html=True
    )

def format_chat_message(message: Dict[str, Any], is_user: bool = False) -> None:
    """Format and display a chat message with citations"""
    with st.chat_message("user" if is_user else "assistant"):
        if is_user:
            st.write(message['question'])
        else:
            st.write(message['answer'])
            if 'citations' in message and message['citations']:
                with st.expander("📚 Sources"):
                    for citation in message['citations']:
                        st.markdown(
                            f"""
                            **{citation['source']}**  
                            {citation['text']}  
                            Relevance: {format_percentage(citation['relevance'])}
                            """
                        )

def get_impact_color(impact: float) -> str:
    """Get color based on impact score"""
    if impact >= 8:
        return '#ffe6e6'  # Light red for high impact
    elif impact >= 5:
        return '#fff3e6'  # Light orange for medium impact
    else:
        return '#e6ffe6'  # Light green for low impact

def initialize_session_state() -> None:
    """Initialize session state variables"""
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    if 'job_id' not in st.session_state:
        st.session_state.job_id = None
    if 'analysis_results' not in st.session_state:
        st.session_state.analysis_results = None
    if 'user_id' not in st.session_state:
        # In a real app, this would come from auth
        st.session_state.user_id = 'demo-user-123'

def show_error_message(error: str, level: str = "error") -> None:
    """Display error message with appropriate styling"""
    if level == "error":
        st.error(f"❌ {error}")
    elif level == "warning":
        st.warning(f"⚠️ {error}")
    else:
        st.info(f"ℹ️ {error}")

def generate_spending_csv(categories: Dict[str, float]) -> str:
    """Generate CSV data for spending categories"""
    df = pd.DataFrame(list(categories.items()), columns=['Category', 'Amount'])
    
    # Add percentage column
    total_spend = df['Amount'].sum()
    df['Percentage'] = (df['Amount'] / total_spend * 100).round(1)
    
    # Sort by amount descending
    df = df.sort_values('Amount', ascending=False)
    
    # Create CSV string
    output = io.StringIO()
    df.to_csv(output, index=False)
    return output.getvalue()

def format_currency(amount: float) -> str:
    """Format currency values consistently"""
    return f"${amount:,.2f}"

def get_trend_indicator(value: float) -> str:
    """Get trend indicator arrow based on value"""
    if value > 0:
        return "↗️"  # Up arrow for positive
    elif value < 0:
        return "↘️"  # Down arrow for negative
    return "➡️"  # Right arrow for neutral

def format_percentage(value: float) -> str:
    """Format percentage values consistently"""
    return f"{value:+.1f}%" if value != 0 else "0%"