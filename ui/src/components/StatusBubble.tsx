import React from 'react';

export interface BubbleMessage {
  id: string;
  skill: string;
  event: string;
  message: string;
  timestamp: Date;
}

interface StatusBubbleProps {
  messages: BubbleMessage[];
}

export const StatusBubble: React.FC<StatusBubbleProps> = ({ messages }) => {
  if (messages.length === 0) return null;

  return (
    <div className="status-bubbles-container">
      {messages.map((msg) => (
        <div key={msg.id} className="status-bubble">
          <div className="status-bubble-header">
            {msg.skill} &bull; {msg.event.replace('_', ' ')}
          </div>
          <div className="status-bubble-body">
            {msg.message}
          </div>
        </div>
      ))}
    </div>
  );
};

export default StatusBubble;
