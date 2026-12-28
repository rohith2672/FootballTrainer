import { Component } from 'react';
import { AlertIcon } from './icons';
import { shouldResetBoundary } from '../lib/errorBoundary.js';

/** Shows a fallback when its children crash; a new `resetKey` tries them again. */
export default class ErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidUpdate(prevProps, prevState) {
    if (shouldResetBoundary(prevProps, prevState, this.props, this.state)) {
      this.setState({ failed: false });
    }
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="error-card" role="alert">
        <div className="error-icon"><AlertIcon size={40} /></div>
        <h2>This page stopped working</h2>
        <p>Something went wrong while showing it. Reload to try again, or open another page from the menu.</p>
        <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
          Reload page
        </button>
      </div>
    );
  }
}
