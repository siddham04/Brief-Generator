import React from 'react';
import Question from './ResearchBlocks/Question';
import Report from './ResearchBlocks/Report';
import Sources from './ResearchBlocks/Sources';
import ImageSection from './ResearchBlocks/ImageSection';
import SubQuestions from './ResearchBlocks/elements/SubQuestions';
import LogsSection from './ResearchBlocks/LogsSection';
import AccessReport from './ResearchBlocks/AccessReport';
import QuerySearchStorage from './ResearchBlocks/QuerySearchStorage';
import LlmContentTrace from './ResearchBlocks/LlmContentTrace';
import UrlDataCollection from './ResearchBlocks/UrlDataCollection';
import { preprocessOrderedData } from '../utils/dataProcessing';
import { Data } from '../types/data';

interface ResearchResultsProps {
  orderedData: Data[];
  answer: string;
  allLogs: any[];
  chatBoxSettings: any;
  handleClickSuggestion: (value: string) => void;
  currentResearchId?: string;
  isProcessingChat?: boolean;
  onShareClick?: () => void;
}

export const ResearchResults: React.FC<ResearchResultsProps> = ({
  orderedData,
  answer,
  allLogs,
  chatBoxSettings,
  handleClickSuggestion,
  currentResearchId,
  isProcessingChat = false,
  onShareClick
}) => {
  const groupedData = preprocessOrderedData(orderedData);
  const pathData = groupedData.find(data => data.type === 'path');
  const initialQuestion = groupedData.find(data => data.type === 'question');
  const querySearchStorageData = groupedData.find(
    (data): data is { type: 'query_search_storage'; query_search_storage: any[] } =>
      data.type === 'query_search_storage'
  );
  const llmContentTraceData = groupedData.find(
    (data): data is { type: 'llm_content_trace'; llm_content_trace: any[] } =>
      data.type === 'llm_content_trace'
  );
  const urlDataCollectionData = groupedData.find(
    (data): data is { type: 'url_data_collection'; url_data_collection: any[] } =>
      data.type === 'url_data_collection'
  );

  const chatComponents = groupedData
    .filter(data => {
      if (data.type === 'question' && data === initialQuestion) {
        return false;
      }
      return (data.type === 'question' || data.type === 'chat');
    })
    .map((data, index) => {
      if (data.type === 'question') {
        return <Question key={`question-${index}`} question={data.content} />;
      } else {
        return <Report key={`chat-${index}`} answer={data.content} />;
      }
    });

  const sourceComponents = groupedData
    .filter(data => data.type === 'sourceBlock')
    .map((data, index) => (
      <Sources key={`sourceBlock-${index}`} sources={data.items}/>
    ));

  const imageComponents = groupedData
    .filter(data => data.type === 'imagesBlock')
    .map((data, index) => (
      <ImageSection key={`images-${index}-${data.metadata?.length || 0}`} metadata={data.metadata} />
    ));

  const initialReport = groupedData.find(data => data.type === 'reportBlock');
  const finalReport = groupedData
    .filter(data => data.type === 'reportBlock')
    .pop();
  const subqueriesComponent = groupedData.find(data => data.content === 'subqueries');

  return (
    <>
      {initialQuestion && <Question question={initialQuestion.content} />}
      {orderedData.length > 0 && <LogsSection logs={allLogs} />}
      {subqueriesComponent && (
        <SubQuestions
          metadata={subqueriesComponent.metadata}
          handleClickSuggestion={handleClickSuggestion}
        />
      )}
      {sourceComponents}
      {imageComponents}
      {querySearchStorageData && (
        <QuerySearchStorage query_search_storage={querySearchStorageData.query_search_storage} />
      )}
      {llmContentTraceData && (
        <LlmContentTrace llm_content_trace={llmContentTraceData.llm_content_trace} />
      )}
      {urlDataCollectionData && (
        <UrlDataCollection url_data_collection={urlDataCollectionData.url_data_collection} />
      )}
      {finalReport && <Report answer={finalReport.content} researchId={currentResearchId} />}
      {pathData && <AccessReport accessData={pathData.output} report={answer} chatBoxSettings={chatBoxSettings} onShareClick={onShareClick} />}
      {chatComponents}
    </>
  );
}; 