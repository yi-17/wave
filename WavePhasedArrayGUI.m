function WavePhasedArrayGUI
% WavePhasedArrayGUI_Fixed - Phased array water wave simulation GUI 


%% Parameters (defaults)
Omega = 2*pi*2;           % 波动角频率
K = 2*pi*0.8;             % 波数
A = 10;                   % 振幅
Diffphase = 2*pi*-0.02;   % 相位差
NumSources = 20;          % 源个数
Disofparticles = 0.5;     % 源间距
xlimVal = 20;             % X范围
ylimVal = 20;             % Y范围
Nx = 300; Ny = 300;       % 网格点数
dt = 0.03;                % 时间步长
curTime = 0;              % 初始时间
ZCap = 1.2*A;               % 可视化截断

%% Grid
x = linspace(-xlimVal, xlimVal, Nx);
y = linspace(-ylimVal, ylimVal, Ny);
[X,Y] = meshgrid(x,y);

% 预计算rho/theta
[rho, theta] = precomputeRhoTheta(X, Y, NumSources, Disofparticles);

%% 创建窗口
hFig = figure('Name','Phased Array Water Wave GUI (Fixed)','NumberTitle','off', ...
    'MenuBar','none','ToolBar','none','Units','pixels','Position',[200 100 1200 800], ...
    'CloseRequestFcn',@figClose);

% 上方主图
axMain = axes('Parent',hFig,'Units','normalized','Position',[0.08 0.42 0.6 0.55]);
surfH = surf(axMain,X,Y,zeros(size(X)),'EdgeColor','none');
xlabel(axMain,'x (m)'); ylabel(axMain,'y (m)'); zlabel(axMain,'Amplitude (m)');
title(axMain,'Phased Array Wave Field (3D)');
view(axMain,30,30);
zlim(axMain,[-ZCap ZCap]);
caxis(axMain,[-ZCap ZCap]);
rotate3d(axMain,'on');
colormap(axMain,'parula');
shading(axMain,'interp');
colorbar(axMain);

% 3D 截面指示器
hold(axMain, 'on');
% Y截面线/平面（初始 y=0）
sectionLineH = plot3(axMain, x, zeros(size(x)), zeros(size(x)), 'r-', 'LineWidth', 3);
[sectionX, sectionZ] = meshgrid(x, linspace(-A*2, A*2, 50));
sectionYgrid = zeros(size(sectionX));
sectionPlaneH = surf(axMain, sectionX, sectionYgrid, sectionZ, ...
    'FaceAlpha', 0.2, 'EdgeColor', 'none', 'FaceColor', 'red');
set(sectionPlaneH, 'Visible', 'off');

% X截面线/平面（初始 x=0）
sectionLineV = plot3(axMain, zeros(size(y)), y, zeros(size(y)), 'b-', 'LineWidth', 3);
[sectionYV, sectionZV] = meshgrid(y, linspace(-A*2, A*2, 50));
sectionXV = zeros(size(sectionYV));
sectionPlaneV = surf(axMain, sectionXV, sectionYV, sectionZV, ...
    'FaceAlpha', 0.2, 'EdgeColor', 'none', 'FaceColor', 'blue');
set(sectionPlaneV, 'Visible', 'off');
hold(axMain, 'off');

% 下方副图
axAux = axes('Parent',hFig,'Units','normalized','Position',[0.08 0.08 0.6 0.25]);
lineHY = plot(axAux, x, zeros(size(x)),'r-','LineWidth',1.5); hold(axAux,'on');
lineVX = plot(axAux, y, zeros(size(y)),'b-','LineWidth',1.5); hold(axAux,'off');
title(axAux,'Cross-section slice (linked to 3D view)');
xlabel(axAux,'x / y (m)'); ylabel(axAux,'Amplitude (m)');
legend(axAux,{'Y-slice (Z(x, y0))','X-slice (Z(x0, y))'},'Location','best');
grid(axAux,'on'); box(axAux,'on');

%% 控制面板
ctrlPanel = uipanel('Parent',hFig,'Title','Controls','FontWeight','bold', ...
    'Units','normalized','Position',[0.72 0.08 0.25 0.9]);

addSlider(ctrlPanel,'\omega',Omega,0,50,0.93,@omegaCb);
addSlider(ctrlPanel,'k',K,0,10,0.85,@kCb);
addSlider(ctrlPanel,'A',A,1,30,0.77,@aCb);
addSlider(ctrlPanel,'\Delta\phi',Diffphase,-2*pi,2*pi,0.69,@phaseCb);
uicontrol(ctrlPanel,'Style','text','String','N','Units','normalized', ...
    'Position',[0.05 0.62 0.3 0.05]);
eN = uicontrol(ctrlPanel,'Style','edit','Units','normalized','Position',[0.4 0.63 0.55 0.05], ...
    'String',num2str(NumSources),'Callback',@nCb);
tSlider = addSlider(ctrlPanel,'t',curTime,0,100,0.58,@timeCb);
uicontrol(ctrlPanel,'Style','text','String','Section X','Units','normalized','Position',[0.1 0.51 0.3 0.05]);
sectionXSlider = uicontrol(ctrlPanel,'Style','slider','Units','normalized','Position',[0.4 0.52 0.55 0.05], ...
    'Min',-xlimVal,'Max',xlimVal,'Value',0,'Callback',@sectionXCb);
sectionXText = uicontrol(ctrlPanel,'Style','text','Units','normalized','Position',[0.4 0.48 0.55 0.03], ...
 'String','X = 0.00 m');
%截面位置控制
uicontrol(ctrlPanel,'Style','text','String','Section Y','Units','normalized','Position',[0.1 0.44 0.3 0.05]);
sectionSlider = uicontrol(ctrlPanel,'Style','slider','Units','normalized','Position',[0.4 0.45 0.55 0.04], ...
    'Min',-ylimVal,'Max',ylimVal,'Value',0,'Callback',@sectionCb);
sectionText = uicontrol(ctrlPanel,'Style','text','Units','normalized','Position',[0.4 0.41 0.55 0.03], ...
    'String','Y = 0.00 m');

% Zcap 滑块
zcapSlider = addSlider(ctrlPanel,'Z_{cap}',ZCap,0,3*A,0.36,@zcapCb);

% 截面显示选项
sectionModeBtn = uicontrol(ctrlPanel,'Style','pushbutton','Units','normalized','Position',[0.06 0.29 0.6 0.05], ...
    'String','Show Y-Section Plane','Callback',@toggleSectionPlaneY);
sectionModeBtnX = uicontrol(ctrlPanel,'Style','pushbutton','Units','normalized','Position',[0.06 0.24 0.6 0.05], ...
    'String','Show X-Section Plane','Callback',@toggleSectionPlaneX);

modeGroup = uibuttongroup('Parent',ctrlPanel,'Title','Display Mode', ...
    'Units','normalized','Position',[0.72 0.08 0.25 0.12]); 
rbBoth  = uicontrol(modeGroup,'Style','radiobutton','String','Both', ...
    'Units','normalized','Position',[0.05 0.62 0.84 0.20]);
rbYonly = uicontrol(modeGroup,'Style','radiobutton','String','Y only', ...
    'Units','normalized','Position',[0.05 0.32 0.84 0.20]);
rbXonly = uicontrol(modeGroup,'Style','radiobutton','String','X only', ...
    'Units','normalized','Position',[0.05 0.02 0.84 0.20]);
modeGroup.SelectionChangedFcn = @displayModeCb;

bStart = uicontrol(ctrlPanel,'Style','pushbutton','Units','normalized','Position',[0.06 0.13 0.5 0.08], ...
    'String','Start','Callback',@startStopCb);
statusTxt = uicontrol(ctrlPanel,'Style','text','Units','normalized','Position',[0.06 0.07 0.5 0.05], ...
    'String','Stopped','ForegroundColor','r');

%% Timer
tObj = timer('ExecutionMode','fixedRate','Period',dt,'TimerFcn',@timerStep);

%% 数据存储
data = struct();
data.X = X; data.Y = Y; data.x = x; data.y = y;
data.rho = rho; data.theta = theta; data.z = zeros(size(rho));
data.surfH = surfH; 
data.lineHY = lineHY;    % 红色：Y-slice
data.lineVX = lineVX;    % 蓝色：X-slice
data.axMain = axMain; data.axAux = axAux;
data.Omega = Omega; data.K = K; data.A = A;
data.Diffphase = Diffphase; data.NumSources = NumSources;
data.Disofparticles = Disofparticles;
data.curTime = curTime; data.running = false; data.dt = dt;
data.tObj = tObj;
data.bStart = bStart; data.statusTxt = statusTxt; data.eN = eN;
data.ZCap = ZCap;

% 新增存储：滑块/平面/模式
data.sectionLineH = sectionLineH;
data.sectionPlaneH = sectionPlaneH;
data.sectionSlider = sectionSlider;
data.sectionText = sectionText;
data.sectionModeBtn = sectionModeBtn;
data.showSectionPlane = false;

data.sectionLineV = sectionLineV;
data.sectionPlaneV = sectionPlaneV;
data.sectionXSlider = sectionXSlider;
data.sectionXText = sectionXText;
data.sectionModeBtnX = sectionModeBtnX;
data.showSectionPlaneX = false;

data.modeGroup = modeGroup;
data.rbBoth = rbBoth; data.rbYonly = rbYonly; data.rbXonly = rbXonly;
data.displayMode = 'Both';

% 需要后续联动的控件
data.zcapSlider = zcapSlider;
data.tSlider = tSlider;

guidata(hFig,data);

%% ===== 回调函数们 =====
    function [rho,theta] = precomputeRhoTheta(X,Y,N,Dis)
        [Ny_, Nx_] = size(X);
        rho = zeros(Ny_,Nx_,N); theta = zeros(Ny_,Nx_,N);
        for ii=1:N
            xs = (ii-1 - (N-1)/2)*Dis;
            [t,r] = cart2pol(X - xs, Y);
            theta(:,:,ii)=t; 
            rho(:,:,ii)=max(r, 1e-9); % 稳定的半径下限
        end
    end

    function omegaCb(src,~)
        d = guidata(hFig); d.Omega = get(src,'Value'); guidata(hFig,d);
    end
    function kCb(src,~)
        d = guidata(hFig); d.K = get(src,'Value'); guidata(hFig,d);
    end

    function aCb(src,~)
        d = guidata(hFig); 
        d.A = get(src,'Value');

        % 振幅变化时，重建截面平面Z范围
        [sectionXgrid, sectionZ] = meshgrid(d.x, linspace(-2*d.A, 2*d.A, 50));
        set(d.sectionPlaneH, 'XData', sectionXgrid, 'ZData', sectionZ);

        [sectionYV, sectionZV] = meshgrid(d.y, linspace(-2*d.A, 2*d.A, 50));
        set(d.sectionPlaneV, 'YData', sectionYV, 'ZData', sectionZV);

        % 同步ZCap滑块范围与当前显示范围
        if isgraphics(d.zcapSlider)
            set(d.zcapSlider,'Max',3*d.A);
            newZCap = min(max(d.ZCap, get(d.zcapSlider,'Min')), get(d.zcapSlider,'Max'));
            d.ZCap = newZCap;
            zlim(d.axMain,[-d.ZCap d.ZCap]);
            caxis(d.axMain,[-d.ZCap d.ZCap]);
        end

        guidata(hFig,d);
        if ~d.running
            renderFrame(d);
        end
    end

    function phaseCb(src,~)
        d = guidata(hFig); d.Diffphase = get(src,'Value'); guidata(hFig,d);
    end
    function nCb(src,~)
        val = round(str2double(get(src,'String')));
        val = max(1,min(200,val));
        d = guidata(hFig);
        d.NumSources = val;
        set(src,'String',num2str(val));
        [d.rho, d.theta] = precomputeRhoTheta(d.X, d.Y, d.NumSources, d.Disofparticles);
        d.z = zeros(size(d.rho));
        guidata(hFig,d);
    end
    function timeCb(src,~)
        d = guidata(hFig); d.curTime = get(src,'Value'); guidata(hFig,d);
        if ~d.running
            renderFrame(d);
        end
    end
    
    function sectionCb(src,~)
         % 截面位置回调函数
        d = guidata(hFig);
        sectionY_ = get(src,'Value');
        set(d.sectionText, 'String', sprintf('Y = %.2f m', sectionY_));
        guidata(hFig,d);
        if ~d.running
            renderFrame(d);
        end
    end
    function sectionXCb(src,~)
        d = guidata(hFig);
        sectionX_ = get(src,'Value');
        set(d.sectionXText, 'String', sprintf('X = %.2f m', sectionX_));
        guidata(hFig,d);
        if ~d.running
            renderFrame(d);
        end
    end

   function zcapCb(src,~)
        d = guidata(hFig);
        d.ZCap = max(0, get(src,'Value'));  % ZCap 非负
        zlim(d.axMain,[-d.ZCap d.ZCap]);
        caxis(d.axMain,[-d.ZCap d.ZCap]);
        guidata(hFig,d);
        if ~d.running
            renderFrame(d);
        end
   end

   function toggleSectionPlaneY(~,~)
        d = guidata(hFig);
        d.showSectionPlane = ~d.showSectionPlane;
        if d.showSectionPlane
            set(d.sectionModeBtn, 'String', 'Hide Y-Section Plane');
        else
            set(d.sectionModeBtn, 'String', 'Show Y-Section Plane');
        end
        guidata(hFig,d);
   end
    function toggleSectionPlaneX(~,~)
        d = guidata(hFig);
        d.showSectionPlaneX = ~d.showSectionPlaneX;
        if d.showSectionPlaneX
            set(d.sectionModeBtnX, 'String', 'Hide X-Section Plane');
        else
            set(d.sectionModeBtnX, 'String', 'Show X-Section Plane');
        end
        guidata(hFig,d);
    end

    function startStopCb(~,~)
        d = guidata(hFig);
        if d.running
            try stop(d.tObj); catch, end
            d.running = false; 
            set(d.bStart,'String','Start'); set(d.statusTxt,'String','Stopped','ForegroundColor','r');
        else
            try start(d.tObj); catch, end
            d.running = true; 
            set(d.bStart,'String','Stop'); set(d.statusTxt,'String','Running','ForegroundColor','g');
        end
        guidata(hFig,d);
    end

    function timerStep(~,~)
        % 关闭竞态保护
        if ~ishghandle(hFig)
            try stop(tObj);delete(tObj); catch, end
            return
        end
        d = guidata(hFig);
        d.curTime = d.curTime + d.dt;

        % 可选：同步时间滑块显示（循环显示）
        if isgraphics(d.tSlider)
            tmax = get(d.tSlider,'Max');
            set(d.tSlider, 'Value', mod(d.curTime, tmax));
        end

        guidata(hFig,d);
        renderFrame(d);
    end

    function displayModeCb(~,evt)
        d = guidata(hFig);
        d.displayMode = evt.NewValue.String;   % 'Both' | 'Y only' | 'X only'
        guidata(hFig,d);
        if ~d.running
            renderFrame(d);
        end
    end

    function renderFrame(d)
        % ====== 向量化波场计算 ======
        Ns = d.NumSources;
        jj = reshape(0:Ns-1, 1, 1, []);              % (0..Ns-1)
        phase = d.Diffphase * jj;                    % 1x1xNs
        arg = d.Omega*d.curTime - d.K.*d.rho + phase; % Ny x Nx x Ns
        Z3 = d.A .* cos(arg) ./ d.rho;               % Ny x Nx x Ns
        d.Z = sum(Z3, 3);                            % Ny x Nx

        % 仅用于可视化的截断
        d.Z = max(min(d.Z,  d.ZCap), -d.ZCap);
        zlim(d.axMain,[-d.ZCap d.ZCap]);
        caxis(d.axMain,[-d.ZCap d.ZCap]);

        set(d.surfH,'ZData',d.Z);

        % ====== 截面位置 ======
        try
            if d.running
                sectionY_ = get(d.sectionSlider, 'Value');
            else
                ct = get(d.axMain,'CameraTarget'); 
                sectionY_ = ct(2);
                set(d.sectionSlider, 'Value', sectionY_);
                set(d.sectionText, 'String', sprintf('Y = %.2f m', sectionY_));
            end
        catch
            sectionY_ = get(d.sectionSlider, 'Value');
        end
        sectionX_ = get(d.sectionXSlider, 'Value');

        % 取最近采样行/列
        [~, idxY] = min(abs(d.y - sectionY_));
        if idxY>=1 && idxY<=size(d.Z,1), rowZ = d.Z(idxY,:); else, rowZ = zeros(1,length(d.x)); end

        [~, idxX] = min(abs(d.x - sectionX_));
        if idxX>=1 && idxX<=size(d.Z,2), colZ = d.Z(:,idxX).'; else, colZ = zeros(1,length(d.y)); end

        % 更新 3D 截面线
        set(d.sectionLineH, 'XData', d.x, 'YData', sectionY_*ones(size(d.x)), 'ZData', rowZ);
        set(d.sectionLineV, 'XData', sectionX_*ones(size(d.y)), 'YData', d.y, 'ZData', colZ);

        % 移动截面平面（注意用 get 获取维度）
        if d.showSectionPlane
            YDataH = get(d.sectionPlaneH,'YData');
            set(d.sectionPlaneH,'YData', sectionY_ * ones(size(YDataH)));
        end
        if d.showSectionPlaneX
            XDataV = get(d.sectionPlaneV,'XData');
            set(d.sectionPlaneV,'XData', sectionX_ * ones(size(XDataV)));
        end

        % 更新副图曲线
        set(d.lineHY,'XData',d.x,'YData',rowZ);   
        set(d.lineVX,'XData',d.y,'YData',colZ);   

        % ====== 统一的可见性与坐标轴处理 ======
        showH = strcmp(d.displayMode,'Both') || strcmp(d.displayMode,'Y only');
        showV = strcmp(d.displayMode,'Both') || strcmp(d.displayMode,'X only');

        set(d.lineHY,'Visible', onoff(showH));
        set(d.lineVX,'Visible', onoff(showV));
        set(d.sectionLineH,'Visible', onoff(showH));
        set(d.sectionLineV,'Visible', onoff(showV));

        set(d.sectionPlaneH,'Visible', onoff(showH && d.showSectionPlane));
        set(d.sectionPlaneV,'Visible', onoff(showV && d.showSectionPlaneX));

        % 副图坐标：固定X范围，只自适应Y范围，避免闪烁
        if showH && showV
            minZ = min([rowZ(:); colZ(:)]);
            maxZ = max([rowZ(:); colZ(:)]);
            xlim(d.axAux, [min(d.x(1), d.y(1))  max(d.x(end), d.y(end))]); % 取联合范围
            xlabel(d.axAux,'x / y (m)');
        elseif showH
            minZ = min(rowZ); maxZ = max(rowZ);
            xlim(d.axAux, [d.x(1) d.x(end)]);
            xlabel(d.axAux,'x (m)');
        else % showV
            minZ = min(colZ); maxZ = max(colZ);
            xlim(d.axAux, [d.y(1) d.y(end)]);
            xlabel(d.axAux,'y (m)');
        end
        if ~isfinite(minZ) || ~isfinite(maxZ) || minZ==maxZ
            pad = max(1, d.ZCap*0.1);
            ylim(d.axAux, [-pad, pad]);
        else
            pad = 0.02*(maxZ-minZ + eps);
            ylim(d.axAux, [minZ-pad, maxZ+pad]);
        end

        guidata(hFig,d);
        drawnow limitrate
    end

    function figClose(~,~)
        d = guidata(hFig);
        try
            if isfield(d,'tObj') && isa(d.tObj,'timer') && isvalid(d.tObj)
                stop(d.tObj); delete(d.tObj);
            end
        catch
        end
        if ishghandle(hFig), delete(hFig); end
    end

    function h = addSlider(parent,label,val,minv,maxv,posY,cb)
        uicontrol(parent,'Style','text','String',label,'Units','normalized', ...
            'Position',[0.05 posY 0.3 0.05]);
        h = uicontrol(parent,'Style','slider','Units','normalized','Position',[0.4 posY 0.55 0.05], ...
            'Min',minv,'Max',maxv,'Value',val,'Callback',cb);
    end

    function s = onoff(tf)
        if tf, s='on'; else, s='off'; end
    end
end